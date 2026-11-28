"""Gap-up open-candle day trade (docs/specs/gap-open-candle-spec.md).

- Shortlist (known at 09:30): premarket gap >= 3% (last premarket close vs
  the prior regular close), premarket price >= $5, 20-day ADV >= 1M,
  premarket volume >= 100k, premarket RVOL >= 2x, an S&P 500 member at the
  last month-end snapshot before the day. Top 5 per day by RVOL (variant:
  by gap minus SPY's open gap).
- First candle (5 or 15 minutes): green -> long, red -> short, a body under
  0.1% of the open -> skip. Stop at the candle's low (long) / high (short).
- Entry: break of the candle high (low) before 11:00, filled at the level or
  at the bar's open if it opens beyond it; variant: the next bar's open.
  Risk must be 0.2%-3% of the price, both as planned and at the real fill. Optional VWAP filter: the bar
  before entry must close above (long) / below (short) session VWAP.
- Exit: `target_r` x filled risk, the stop, or the close of `exit_bar`
  (15:55, or 11:25 for an 11:30 time stop); see `resolve_exit`.
- Portfolio: 1% of start-of-day equity at risk, 25% notional cap, whole
  shares, at most 3 positions open at once, fills in time order. A position
  exiting on the bar a new one enters still holds its slot (conservative). Optional
  market filter: no long when SPY opens down more than 0.3%, no short when
  it opens up more than 0.3%.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import time
from typing import Any

import numpy as np
import pandas as pd

from .gap_and_go import SESSION_OPEN, resolve_exit


@dataclass(frozen=True)
class OCParams:
    candle_minutes: int = 5
    entry: str = "break"  # or "close"
    target_r: float = 2.0
    exit_bar: time = time(15, 55)
    vwap_filter: bool = False
    slippage: float = 0.0005
    doji_pct: float = 0.001
    min_risk_pct: float = 0.002
    max_risk_pct: float = 0.03
    last_entry: time = time(11, 0)
    max_open_mismatch: float = 0.03
    #: Size of the bars passed in; the candle spans candle_minutes of them.
    bar_minutes: int = 5


@dataclass(frozen=True)
class ShortlistParams:
    gap_min: float = 0.03
    min_price: float = 5.0
    min_adv: float = 1_000_000.0
    min_pm_volume: float = 100_000.0
    min_rvol: float = 2.0
    top_n: int = 5
    rank_by: str = "rvol"  # or "rel_gap"


def member_on(rows: pd.DataFrame, membership: pd.DataFrame) -> np.ndarray:
    """True where `ticker` is in the last snapshot dated before `date`; days
    before the first snapshot use the first one."""
    snaps = pd.DatetimeIndex(sorted(membership["date"].unique()))
    members = membership.groupby("date")["ticker"].agg(set)
    pos = snaps.searchsorted(pd.DatetimeIndex(rows["date"]), side="left") - 1
    pos = np.clip(pos, 0, len(snaps) - 1)
    return np.array(
        [t in members[snaps[p]] for t, p in zip(rows["ticker"], pos)], dtype=bool
    )


def shortlist(cands: pd.DataFrame, p: ShortlistParams) -> pd.DataFrame:
    """Top `top_n` candidates per day with a 1-based `rank`."""
    ok = (
        (cands["pm_gap"] >= p.gap_min - 1e-12)
        & (cands["pm_last"] >= p.min_price)
        & (cands["adv20"] >= p.min_adv)
        & (cands["pm_volume"] >= p.min_pm_volume)
        & (cands["pm_rvol"] >= p.min_rvol - 1e-12)
        & cands["member"].astype(bool)
    )
    s = cands[ok].copy()
    if p.rank_by == "rvol":
        s["rank_score"] = s["pm_rvol"]
    elif p.rank_by == "rel_gap":
        s["rank_score"] = s["pm_gap"] - s["spy_gap"]
    else:
        raise ValueError(f"unknown rank_by {p.rank_by!r}")
    s = s.sort_values(
        ["date", "rank_score", "pm_gap"], ascending=[True, False, False], kind="stable"
    )
    s["rank"] = s.groupby("date").cumcount() + 1
    return s[s["rank"] <= p.top_n].reset_index(drop=True)


def simulate_open_candle(
    day: pd.DataFrame, p: OCParams, daily_open: float | None = None
) -> dict[str, Any]:
    """One shortlisted ticker-day of 5-minute bars. `status` is one of
    no_first_bar, data_mismatch, doji, small_risk, large_risk, no_trigger,
    vwap_block, gap_past_stop or traded."""
    n = p.candle_minutes // p.bar_minutes
    # Compare wall-clock times, not index dtypes (parquet reads back [us]).
    want = [
        (
            pd.Timestamp.combine(pd.Timestamp("2000-01-01"), SESSION_OPEN)
            + pd.Timedelta(minutes=p.bar_minutes * j)
        ).time()
        for j in range(n)
    ]
    if len(day) < n or [ts.time() for ts in day.index[:n]] != want:
        return {"status": "no_first_bar"}
    o = day["Open"].to_numpy(float)
    h = day["High"].to_numpy(float)
    lo = day["Low"].to_numpy(float)
    c = day["Close"].to_numpy(float)
    v = day["Volume"].to_numpy(float)
    if (
        daily_open is not None
        and pd.notna(daily_open)
        and abs(o[0] / daily_open - 1) > p.max_open_mismatch
    ):
        return {"status": "data_mismatch"}
    c_open, c_close = o[0], c[n - 1]
    c_high, c_low = h[:n].max(), lo[:n].min()
    if abs(c_close - c_open) < p.doji_pct * c_open:
        return {"status": "doji"}
    long = c_close > c_open
    sign = 1.0 if long else -1.0
    stop = c_low if long else c_high
    res: dict[str, Any] = {"direction": "long" if long else "short", "stop": stop}
    slip = p.slippage
    level = (c_high if long else c_low) if p.entry == "break" else c_close
    planned = level * (1 + sign * slip)
    risk_pct = sign * (planned - stop) / planned
    if risk_pct < p.min_risk_pct:
        return {**res, "status": "small_risk"}
    if risk_pct > p.max_risk_pct:
        return {**res, "status": "large_risk"}

    times = np.array([ts.time() for ts in day.index])
    if p.entry == "break":
        window = (np.arange(len(day)) >= n) & (times < p.last_entry)
        broke = window & ((h > level) if long else (lo < level))
        if not broke.any():
            return {**res, "status": "no_trigger"}
        i = int(np.argmax(broke))
        raw = max(o[i], level) if long else min(o[i], level)
    elif p.entry == "close":
        if len(day) <= n:
            return {**res, "status": "no_trigger"}
        i, raw = n, o[n]
    else:
        raise ValueError(f"unknown entry {p.entry!r}")

    if p.vwap_filter:
        typical = (h + lo + c) / 3
        vwap = np.cumsum(typical * v) / np.maximum(np.cumsum(v), 1e-12)
        if sign * (c[i - 1] - vwap[i - 1]) <= 0:
            return {**res, "status": "vwap_block"}

    entry = raw * (1 + sign * slip)
    risk = sign * (entry - stop)
    if risk <= 0:
        return {**res, "status": "gap_past_stop"}
    # The band applies to the real fill too (gap-through or next-bar open).
    if risk / entry < p.min_risk_pct:
        return {**res, "status": "small_risk"}
    if risk / entry > p.max_risk_pct:
        return {**res, "status": "large_risk"}
    target = entry + sign * p.target_r * risk
    k, reason, px = resolve_exit(o, h, lo, c, times, i, stop, target, long, p.exit_bar)
    exit_px = px * (1 - sign * slip)
    return {
        **res,
        "status": "traded",
        "entry_time": day.index[i],
        "entry": entry,
        "target": target,
        "exit_time": day.index[k],
        "exit": exit_px,
        "exit_reason": reason,
        "bars_held": k - i + 1,
        "r_multiple": sign * (exit_px - entry) / risk,
    }


@dataclass
class OCResult:
    trades: pd.DataFrame
    #: End-of-session equity on every session.
    equity: pd.Series
    #: Time-weighted share of start-of-day equity held in positions.
    exposure: pd.Series
    start_equity: float
    skipped: dict[str, int] = field(default_factory=dict)


BARS_PER_DAY = 78
MARKET_BAND = 0.003


def run_oc_portfolio(
    setups: pd.DataFrame,
    sessions: pd.DatetimeIndex,
    start_equity: float = 10_000.0,
    risk_pct: float = 0.01,
    notional_cap: float = 0.25,
    max_open: int = 3,
    directions: tuple[str, ...] = ("long", "short"),
    market_filter: bool = False,
) -> OCResult:
    if "direction" not in setups:  # no row reached a long/short decision
        setups = setups.assign(direction=pd.Series(dtype=object))
    s = setups[(setups["status"] == "traded") & setups["direction"].isin(directions)]
    skipped = {"market": 0, "max_open": 0, "size": 0}
    if market_filter and len(s):
        blocked = ((s["direction"] == "long") & (s["spy_gap"] < -MARKET_BAND)) | (
            (s["direction"] == "short") & (s["spy_gap"] > MARKET_BAND)
        )
        skipped["market"] = int(blocked.sum())
        s = s[~blocked]
    by_day = {d: g for d, g in s.groupby("date")} if len(s) else {}
    equity = start_equity
    curve, expo, taken = [], [], []
    for day in sessions:
        g = by_day.get(day)
        pnl_today = held = 0.0
        if g is not None:
            open_until: list[pd.Timestamp] = []
            for row in g.sort_values("entry_time", kind="stable").itertuples(
                index=False
            ):
                open_until = [t for t in open_until if t >= row.entry_time]
                if len(open_until) >= max_open:
                    skipped["max_open"] += 1
                    continue
                shares = math.floor(
                    min(
                        equity * risk_pct / abs(row.entry - row.stop),
                        equity * notional_cap / row.entry,
                    )
                )
                if shares < 1:
                    skipped["size"] += 1
                    continue
                sign = 1.0 if row.direction == "long" else -1.0
                pnl = shares * sign * (row.exit - row.entry)
                bars = (row.exit_time - row.entry_time) / pd.Timedelta(minutes=5) + 1
                held += shares * row.entry * bars / BARS_PER_DAY
                open_until.append(row.exit_time)
                taken.append(
                    {
                        **row._asdict(),
                        "shares": shares,
                        "pnl": pnl,
                        "equity_before": equity,
                    }
                )
                pnl_today += pnl
        expo.append(held / equity)
        equity += pnl_today
        curve.append(equity)
    cols = list(setups.columns) + ["shares", "pnl", "equity_before"]
    return OCResult(
        pd.DataFrame(taken, columns=cols),
        pd.Series(curve, index=sessions, dtype=float),
        pd.Series(expo, index=sessions, dtype=float),
        start_equity,
        skipped,
    )


def exposure_matched_spy(
    spy: pd.DataFrame, exposure: pd.Series, start_equity: float
) -> pd.Series:
    """SPY's open-to-close return scaled by the same day's time-weighted
    exposure, compounded: a benchmark that, like the strategy, is never
    held overnight. `spy` has `Open` and `Close` on the exposure's days."""
    spy = spy.reindex(exposure.index)
    r = (spy["Close"] / spy["Open"] - 1).fillna(0.0)
    return (1 + r * exposure).cumprod() * start_equity
