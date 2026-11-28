#!/usr/bin/env python3
"""
Gap-up open-candle day trade (spec: docs/specs/gap-open-candle-spec.md).

    python scripts/open_candle.py download-daily   # Alpaca split-adjusted daily
    python scripts/open_candle.py download-pm      # 5-min premarket, every session
    python scripts/open_candle.py download-5m      # 5-min regular, shortlist days
    python scripts/open_candle.py backtest

Symbols are `config/universe.json` plus every S&P 500 member in
`config/sp500_membership.csv` since 2015-12. Every download is resumable
and stored (see docs/data-catalog.md): `data/intraday/daily_split/`,
`data/intraday/premarket_5m/` and, for shortlist days not already in
`data/intraday/gap_bars/`, `data/intraday/shortlist_bars/`. `backtest`
reads only the cache, writes `data/reports/open_candle.json` and prints
the tables for docs/open-candle.md. Keys come from `.env` and are never
printed.
"""

from __future__ import annotations

import argparse
import datetime as dt
import functools
import json
import logging
import os
import sys
import time
from dataclasses import asdict, replace
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from backend.app.data.loader import flatten_columns  # noqa: E402
from backend.app.quant.intraday.downloader import (  # noqa: E402
    RateLimiter,
    consolidate,
    download_dates,
    with_retry,
)
from backend.app.quant.intraday.gap_and_go import NY  # noqa: E402
from backend.app.quant.intraday.open_candle import (  # noqa: E402
    OCParams,
    ShortlistParams,
    exposure_matched_spy,
    member_on,
    run_oc_portfolio,
    shortlist,
    simulate_open_candle,
)
from backend.app.quant.intraday.pm_breakout import (  # noqa: E402
    PMBParams,
    simulate_pm_breakout,
)
from backend.app.quant.intraday.portfolio import summarize  # noqa: E402
from backend.app.quant.intraday.premarket import (  # noqa: E402
    premarket_features,
    premarket_only,
)
from backend.app.quant.portfolio import suspect_spike  # noqa: E402

INTRADAY = ROOT / "data" / "intraday"
DAILY = INTRADAY / "daily_split"
PM = INTRADAY / "premarket_5m"
PM_STAGING = INTRADAY / "_staging_pm"
GAP_BARS = INTRADAY / "gap_bars"
SL_BARS = INTRADAY / "shortlist_bars"
SL_STAGING = INTRADAY / "_staging_shortlist"
BARS_1M = INTRADAY / "shortlist_bars_1m"
BARS_1M_STAGING = INTRADAY / "_staging_shortlist_1m"
MEMBERSHIP = ROOT / "config" / "sp500_membership.csv"
EVENTS = ROOT / "data" / "edgar" / "events.parquet"
REPORT = ROOT / "data" / "reports" / "open_candle.json"
START = "2016-01-01"
LAST_DAY = "2026-11-26"
SPLIT = pd.Timestamp("2023-01-01")
REQUESTS_PER_MIN = 150

log = logging.getLogger("open_candle")


# ------------------------------------------------------------------ inputs


def universe_symbols() -> list[str]:
    return json.loads((ROOT / "config" / "universe.json").read_text())["symbols"]


def membership() -> pd.DataFrame:
    return pd.read_csv(MEMBERSHIP, parse_dates=["date"])


def all_symbols() -> list[str]:
    return sorted(set(universe_symbols()) | set(membership()["ticker"]))


@functools.lru_cache(maxsize=1)
def spy_daily() -> pd.DataFrame:
    df = flatten_columns(pd.read_parquet(ROOT / "data" / "raw" / "SPY.parquet"))
    return df[~df.index.duplicated(keep="last")].sort_index()


def sessions() -> pd.DatetimeIndex:
    idx = spy_daily().index
    return idx[(idx >= pd.Timestamp(START)) & (idx <= pd.Timestamp(LAST_DAY))]


# --------------------------------------------------------------- downloads


def alpaca_client(timeout: float = 60.0):
    from alpaca.data.historical import StockHistoricalDataClient
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
    key = os.environ.get("ALPACA_API_KEY")
    secret = os.environ.get("ALPACA_SECRET_KEY") or os.environ.get("ALPACA_API_SECRET")
    if not key or not secret:
        sys.exit("ALPACA_API_KEY / ALPACA_SECRET_KEY missing from the environment")
    client = StockHistoricalDataClient(key, secret)
    session = client._session  # alpaca-py sets no timeout of its own
    session.request = functools.partial(session.request, timeout=timeout)
    return client


def bars_request(
    client, symbols, timeframe, start, end, adjustment: str = "split"
) -> pd.DataFrame:
    from alpaca.data.enums import Adjustment, DataFeed
    from alpaca.data.requests import StockBarsRequest

    to_alpaca = {s.replace("-", "."): s for s in symbols}
    req = StockBarsRequest(
        symbol_or_symbols=list(to_alpaca),
        timeframe=timeframe,
        start=start.to_pydatetime(),
        end=end.to_pydatetime(),
        feed=DataFeed.SIP,
        adjustment=Adjustment(adjustment),
    )
    df = client.get_stock_bars(req).df
    if df.empty:
        return pd.DataFrame()
    df = df.reset_index()
    df["symbol"] = df["symbol"].map(lambda s: to_alpaca.get(s, s))
    return df


def cmd_download_daily(args: argparse.Namespace) -> None:
    from alpaca.data.timeframe import TimeFrame

    client = alpaca_client()
    DAILY.mkdir(parents=True, exist_ok=True)
    todo = [s for s in all_symbols() if not (DAILY / f"{s}.parquet").exists()]
    log.info("%d symbols to fetch", len(todo))
    start = pd.Timestamp("2015-11-01", tz=NY)
    end = pd.Timestamp(LAST_DAY, tz=NY) + pd.Timedelta(days=1)
    for i in range(0, len(todo), 100):
        chunk = todo[i:][:100]
        df = with_retry(lambda: bars_request(client, chunk, TimeFrame.Day, start, end))
        got = {}
        if not df.empty:
            df["date"] = pd.to_datetime(df["timestamp"], utc=True).dt.tz_convert(NY)
            df["date"] = df["date"].dt.tz_localize(None).dt.normalize()
            for sym, g in df.groupby("symbol"):
                got[sym] = g
        for sym in chunk:
            g = got.get(sym)
            out = pd.DataFrame(columns=["Open", "High", "Low", "Close", "Volume"])
            if g is not None:
                out = g.set_index("date")[["open", "high", "low", "close", "volume"]]
                out.columns = ["Open", "High", "Low", "Close", "Volume"]
            out.astype(float).to_parquet(DAILY / f"{sym}.parquet")
        log.info("daily %d/%d", min(i + 100, len(todo)), len(todo))


def pm_fetcher():
    from alpaca.data.timeframe import TimeFrame, TimeFrameUnit

    client = alpaca_client()

    def fetch(symbols: list[str], day: dt.date) -> pd.DataFrame:
        start = pd.Timestamp(f"{day} 04:00", tz=NY)
        end = pd.Timestamp(f"{day} 09:30", tz=NY)
        return bars_request(
            client, symbols, TimeFrame(5, TimeFrameUnit.Minute), start, end
        )

    return fetch


def regular_fetcher(minutes: int = 5):
    from alpaca.data.timeframe import TimeFrame, TimeFrameUnit

    client = alpaca_client()

    def fetch(symbols: list[str], day: dt.date) -> pd.DataFrame:
        start = pd.Timestamp(f"{day} 09:30", tz=NY)
        end = pd.Timestamp(f"{day} 16:00", tz=NY)
        return bars_request(
            client, symbols, TimeFrame(minutes, TimeFrameUnit.Minute), start, end
        )

    return fetch


def cmd_download_1m(args: argparse.Namespace) -> None:
    """1-minute regular-session bars for the primary shortlist, so the order
    of the entry and the stop inside a 5-minute bar is known."""
    sl = shortlist_for("rvol", "pit")
    plan: dict[dt.date, list[str]] = {}
    for r in sl.itertuples(index=False):
        plan.setdefault(r.date.date(), []).append(r.ticker)
    log.info("%d ticker-days on %d sessions", len(sl), len(plan))
    stats = download_dates(
        regular_fetcher(1), plan, BARS_1M_STAGING, limiter=RateLimiter(REQUESTS_PER_MIN)
    )
    log.info("download %s", stats)
    rows = consolidate(BARS_1M_STAGING, BARS_1M)
    log.info("wrote %d tickers, %d bars to %s", len(rows), sum(rows.values()), BARS_1M)


def cmd_download_pm(args: argparse.Namespace) -> None:
    syms = all_symbols()
    days = sessions()
    if args.sample:
        days = days.sort_values(ascending=False)[: args.sample].sort_values()
    plan = {d.date(): syms for d in days}
    t0 = time.monotonic()
    stats = download_dates(
        pm_fetcher(),
        plan,
        PM_STAGING,
        chunk=800,
        limiter=RateLimiter(REQUESTS_PER_MIN),
        session=premarket_only,
    )
    log.info("download %s in %.1f min", stats, (time.monotonic() - t0) / 60)
    if not args.sample:
        rows = consolidate(PM_STAGING, PM)
        log.info("wrote %d tickers, %d bars to %s", len(rows), sum(rows.values()), PM)


def cmd_download_5m(args: argparse.Namespace) -> None:
    lists = [
        shortlist_for(rank_by, uni)
        for rank_by in ("rvol", "rel_gap")
        for uni in ("pit", "current")
    ]
    wanted = pd.concat(lists)[["date", "ticker"]].drop_duplicates()
    have = bars_index()
    known = [(t, d) in have for t, d in zip(wanted["ticker"], wanted["date"])]
    missing = wanted[~np.array(known, dtype=bool)]
    plan: dict[dt.date, list[str]] = {}
    for r in missing.itertuples(index=False):
        plan.setdefault(r.date.date(), []).append(r.ticker)
    log.info(
        "%d shortlist ticker-days, %d missing 5-min bars on %d sessions",
        len(wanted),
        len(missing),
        len(plan),
    )
    stats = download_dates(
        regular_fetcher(), plan, SL_STAGING, limiter=RateLimiter(REQUESTS_PER_MIN)
    )
    log.info("download %s", stats)
    rows = consolidate(SL_STAGING, SL_BARS)
    log.info("wrote %d tickers, %d bars to %s", len(rows), sum(rows.values()), SL_BARS)


# --------------------------------------------------------------- features


def load_daily(sym: str) -> pd.DataFrame | None:
    path = DAILY / f"{sym}.parquet"
    if not path.exists():
        return None
    df = pd.read_parquet(path).astype(float).sort_index()
    return df if len(df) else None


@functools.lru_cache(maxsize=1)
def candidates() -> pd.DataFrame:
    """Every ticker-session with a premarket gap >= 1%: the features the
    shortlist ranks on, plus SPY's open gap and both membership flags."""
    spy = spy_daily()
    spy_gap = (spy["Open"] / spy["Close"].shift(1) - 1).rename("spy_gap")
    frames, dropped = [], []
    for sym in all_symbols():
        d = load_daily(sym)
        pm_path = PM / f"{sym}.parquet"
        if d is None or not pm_path.exists():
            dropped.append(sym)
            continue
        if suspect_spike(d["Close"]):
            dropped.append(sym)
            continue
        f = premarket_features(pd.read_parquet(pm_path), d)
        f["adv20"] = d["Volume"].shift(1).rolling(20).mean()
        f["daily_open"] = d["Open"]
        f = f[(f["pm_gap"] >= 0.01) & (f.index >= pd.Timestamp(START))]
        if len(f):
            frames.append(f.rename_axis("date").reset_index().assign(ticker=sym))
    log.info(
        "candidates from %d symbols; no data or spliced: %d", len(frames), len(dropped)
    )
    c = pd.concat(frames, ignore_index=True)
    c = c.merge(spy_gap, left_on="date", right_index=True, how="left")
    c["member_pit"] = member_on(c, membership())
    c["member_current"] = c["ticker"].isin(set(universe_symbols()))
    return c


def shortlist_for(rank_by: str, universe: str) -> pd.DataFrame:
    c = candidates().copy()
    c["member"] = c[f"member_{universe}"]
    return shortlist(c, ShortlistParams(rank_by=rank_by))


def bars_index() -> set[tuple[str, pd.Timestamp]]:
    have = set()
    for folder in (GAP_BARS, SL_BARS):
        for f in folder.glob("*.parquet"):
            idx = pd.read_parquet(f, columns=[]).index
            days = idx.tz_convert(NY).tz_localize(None).normalize().unique()
            have.update((f.stem, d) for d in days)
    return have


def day_bars(ticker: str, dirs=None) -> dict[pd.Timestamp, pd.DataFrame]:
    frames = [
        pd.read_parquet(f / f"{ticker}.parquet")
        for f in (dirs or (GAP_BARS, SL_BARS))
        if (f / f"{ticker}.parquet").exists()
    ]
    if not frames:
        return {}
    bars = pd.concat(frames).sort_index()
    bars = bars[~bars.index.duplicated(keep="last")]
    bars.index = bars.index.tz_convert(NY)
    return {d: g for d, g in bars.groupby(bars.index.tz_localize(None).normalize())}


def _open_candle(day, p, row) -> dict:
    return simulate_open_candle(day, p, daily_open=row.daily_open)


def _pm_breakout(day, p, row) -> dict:
    return simulate_pm_breakout(
        day, row.pm_high, row.pm_low, p, daily_open=row.daily_open, pm_last=row.pm_last
    )


def simulate_all(sl: pd.DataFrame, configs: dict, sim=_open_candle, dirs=None) -> dict:
    out: dict[str, list] = {k: [] for k in configs}
    for ticker, group in sl.groupby("ticker"):
        days = day_bars(ticker, dirs)
        for row in group.itertuples(index=False):
            base = {
                "date": row.date,
                "ticker": ticker,
                "rank": row.rank,
                "pm_gap": row.pm_gap,
                "pm_rvol": row.pm_rvol,
                "spy_gap": row.spy_gap,
            }
            day = days.get(row.date)
            for name, p in configs.items():
                if day is None:
                    out[name].append({**base, "status": "no_bars"})
                else:
                    r = sim(day, p, row)
                    out[name].append({**base, **r})
    return {k: pd.DataFrame(v) for k, v in out.items()}


# ---------------------------------------------------------------- backtest


def grid() -> dict[str, OCParams]:
    out = {}
    for minutes in (5, 15):
        for entry in ("break", "close"):
            for target in (2.0, 3.0):
                for exit_bar, exit_name in (
                    (dt.time(15, 55), "1555"),
                    (dt.time(11, 25), "1130"),
                ):
                    name = f"{minutes}m-{entry}-{target:.0f}R-{exit_name}"
                    out[name] = OCParams(
                        candle_minutes=minutes,
                        entry=entry,
                        target_r=target,
                        exit_bar=exit_bar,
                    )
    return out


PRIMARY = "5m-break-2R-1555"


def period_metrics(setups, days, spy_close, direction, **kw) -> dict:
    s = setups[setups["date"].isin(days)]
    res = run_oc_portfolio(s, days, directions=(direction,), **kw)
    prior = spy_close[spy_close.index < days[0]].iloc[-1:]
    spy = pd.concat([prior, spy_close.reindex(days)])
    m = summarize(res, spy)
    spy_oc = spy_daily()[["Open", "Close"]].astype(float)
    matched = exposure_matched_spy(spy_oc, res.exposure, res.start_equity)
    m["spy_matched_return"] = float(matched.iloc[-1] / res.start_equity - 1)
    m["avg_exposure"] = float(res.exposure.mean())
    m["skipped"] = res.skipped
    return m


def trade_stats(t: pd.DataFrame) -> dict:
    r = t["r_multiple"].astype(float)
    return {
        "trades": int(len(t)),
        "win_rate": float((r > 0).mean()) if len(t) else np.nan,
        "expectancy_r": float(r.mean()) if len(t) else np.nan,
    }


def cmd_backtest(args: argparse.Namespace) -> None:
    t0 = time.monotonic()
    spy_close = spy_daily()["Adj Close"].astype(float)
    days = sessions()
    periods = {"build": days[days < SPLIT], "test": days[days >= SPLIT]}
    configs = grid()
    sl = shortlist_for("rvol", "pit")
    setups = simulate_all(sl, configs)
    out: dict = {
        "span": [str(days[0].date()), str(days[-1].date())],
        "shortlist_days": int(sl["date"].nunique()),
        "shortlist_rows": int(len(sl)),
        "status_counts": setups[PRIMARY]["status"].value_counts().to_dict(),
        "grid": [],
        "filters": [],
        "costs": [],
        "earnings": [],
        "params": {
            "shortlist": asdict(ShortlistParams()),
            "primary": {k: str(v) for k, v in asdict(configs[PRIMARY]).items()},
        },
    }
    for name, s in setups.items():
        for period, ds in periods.items():
            for d in ("long", "short"):
                m = period_metrics(s, ds, spy_close, d)
                out["grid"].append(
                    {"config": name, "period": period, "direction": d, **m}
                )
    # Filters and comparisons on the primary config only.
    p0 = configs[PRIMARY]
    variants = {
        "vwap": (simulate_all(sl, {"x": replace(p0, vwap_filter=True)})["x"], {}),
        "market": (setups[PRIMARY], {"market_filter": True}),
        "rank_rel_gap": (
            simulate_all(shortlist_for("rel_gap", "pit"), {"x": p0})["x"],
            {},
        ),
        "current_universe": (
            simulate_all(shortlist_for("rvol", "current"), {"x": p0})["x"],
            {},
        ),
    }
    for name, (s, kw) in variants.items():
        for period, ds in periods.items():
            for d in ("long", "short"):
                m = period_metrics(s, ds, spy_close, d, **kw)
                out["filters"].append(
                    {"variant": name, "period": period, "direction": d, **m}
                )
    for slip in (0.0, 0.0005, 0.001):
        s = simulate_all(sl, {"x": replace(p0, slippage=slip)})["x"]
        for period, ds in periods.items():
            for d in ("long", "short"):
                m = period_metrics(s, ds, spy_close, d)
                out["costs"].append(
                    {"slippage": slip, "period": period, "direction": d, **m}
                )
    out["earnings"] = earnings_split(setups[PRIMARY], periods)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(out, indent=2, default=str))
    log.info("backtest in %.1f min", (time.monotonic() - t0) / 60)
    print(
        json.dumps(
            {
                k: out[k]
                for k in ("span", "shortlist_days", "shortlist_rows", "status_counts")
            },
            indent=2,
            default=str,
        )
    )
    print(to_markdown(out))


PMB_REPORT = ROOT / "data" / "reports" / "pm_breakout.json"
PMB_PRIMARY = "range-2R-1555"


def pmb_grid() -> dict[str, PMBParams]:
    out = {}
    for stop in ("range", "range_incl", "pm_level"):
        for target in (2.0, 3.0):
            for exit_bar, exit_name in (
                (dt.time(15, 55), "1555"),
                (dt.time(11, 25), "1130"),
            ):
                out[f"{stop}-{target:.0f}R-{exit_name}"] = PMBParams(
                    stop=stop, target_r=target, exit_bar=exit_bar
                )
    return out


def cmd_backtest_pmb(args: argparse.Namespace) -> None:
    spy_close = spy_daily()["Adj Close"].astype(float)
    days = sessions()
    periods = {"build": days[days < SPLIT], "test": days[days >= SPLIT]}
    configs = pmb_grid()
    sl = shortlist_for("rvol", "pit")
    dirs = (BARS_1M,) if args.bars == "1m" else None
    report = PMB_REPORT.with_name(f"pm_breakout_{args.bars}.json")
    setups = simulate_all(sl, configs, _pm_breakout, dirs)
    p0 = configs[PMB_PRIMARY]
    out: dict = {
        "span": [str(days[0].date()), str(days[-1].date())],
        "shortlist_rows": int(len(sl)),
        "status_counts": setups[PMB_PRIMARY]["status"].value_counts().to_dict(),
        "grid": [],
        "filters": [],
        "costs": [],
        "earnings": [],
    }
    for name, s in setups.items():
        for period, ds in periods.items():
            for d in ("long", "short"):
                m = period_metrics(s, ds, spy_close, d)
                out["grid"].append(
                    {"config": name, "period": period, "direction": d, **m}
                )
    cur = simulate_all(shortlist_for("rvol", "current"), {"x": p0}, _pm_breakout, dirs)
    for period, ds in periods.items():
        for d in ("long", "short"):
            m = period_metrics(cur["x"], ds, spy_close, d)
            out["filters"].append(
                {"variant": "current_universe", "period": period, "direction": d, **m}
            )
    for slip in (0.0, 0.0005, 0.001):
        s = simulate_all(sl, {"x": replace(p0, slippage=slip)}, _pm_breakout, dirs)["x"]
        for period, ds in periods.items():
            for d in ("long", "short"):
                m = period_metrics(s, ds, spy_close, d)
                out["costs"].append(
                    {"slippage": slip, "period": period, "direction": d, **m}
                )
    out["earnings"] = earnings_split(setups[PMB_PRIMARY], periods)
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(out, indent=2, default=str))
    print(
        json.dumps(
            {k: out[k] for k in ("span", "shortlist_rows", "status_counts")},
            indent=2,
            default=str,
        )
    )
    print(to_markdown(out, PMB_PRIMARY))


def earnings_split(s: pd.DataFrame, periods: dict) -> list[dict]:
    events = pd.read_parquet(EVENTS)
    earn = set(zip(events["ticker"], pd.to_datetime(events["day0"])))
    rows = []
    for period, ds in periods.items():
        for d in ("long", "short"):
            res = run_oc_portfolio(s[s["date"].isin(ds)], ds, directions=(d,))
            t = res.trades
            flag = np.array(
                [(a, b) in earn for a, b in zip(t["ticker"], t["date"])], dtype=bool
            )
            rows.append(
                {
                    "period": period,
                    "direction": d,
                    "earnings": trade_stats(t[flag]),
                    "other": trade_stats(t[~flag]),
                }
            )
    return rows


def pct(x):
    return "n/a" if pd.isna(x) else f"{x * 100:.1f}%"


def num(x, d=2):
    return "n/a" if pd.isna(x) else f"{x:.{d}f}"


HEAD = (
    "| {label} | Trades | Win | PF | Exp (R) | Total | Max DD | Sharpe | "
    "Exposure | SPY matched | SPY B&H |\n|---|---|---|---|---|---|---|---|---|---|---|"
)


def row(label, m) -> str:
    cells = [
        label,
        str(m["trades"]),
        pct(m["win_rate"]),
        num(m["profit_factor"]),
        num(m["expectancy_r"], 3),
        pct(m["total_return"]),
        pct(m["max_drawdown"]),
        num(m["sharpe"]),
        pct(m["avg_exposure"]),
        pct(m["spy_matched_return"]),
        pct(m["spy_return"]),
    ]
    return "| " + " | ".join(cells) + " |"


def to_markdown(out: dict, primary: str = PRIMARY) -> str:
    lines = []
    for period in ("build", "test"):
        for d in ("long", "short"):
            lines += [f"\n### Grid, {period}, {d}\n", HEAD.format(label="Config")]
            for r in out["grid"]:
                if r["period"] == period and r["direction"] == d:
                    mark = " **(primary)**" if r["config"] == primary else ""
                    lines.append(row(r["config"] + mark, r))
    for period in ("build", "test"):
        lines += [f"\n### Filters on primary, {period}\n", HEAD.format(label="Variant")]
        for r in out["filters"]:
            if r["period"] == period:
                lines.append(row(f"{r['variant']} {r['direction']}", r))
        lines += [
            f"\n### Costs on primary, {period}\n",
            HEAD.format(label="Slippage/side"),
        ]
        for r in out["costs"]:
            if r["period"] == period:
                lines.append(row(f"{r['slippage'] * 100:.2f}% {r['direction']}", r))
    lines += [
        "\n### Earnings-day trades (primary)\n",
        "| Period | Dir | Earnings trades | Win | Exp (R) | Other trades | Win | Exp (R) |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in out["earnings"]:
        e, o = r["earnings"], r["other"]
        lines.append(
            f"| {r['period']} | {r['direction']} | {e['trades']} | "
            f"{pct(e['win_rate'])} | {num(e['expectancy_r'], 3)} | "
            f"{o['trades']} | {pct(o['win_rate'])} | {num(o['expectancy_r'], 3)} |"
        )
    return "\n".join(lines)


def main() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("download-daily")
    d = sub.add_parser("download-pm")
    d.add_argument("--sample", type=int, default=0)
    sub.add_parser("download-5m")
    sub.add_parser("backtest")
    b = sub.add_parser("backtest-pmb")
    b.add_argument("--bars", choices=("5m", "1m"), default="5m")
    sub.add_parser("download-1m")
    args = ap.parse_args()
    {
        "download-daily": cmd_download_daily,
        "download-pm": cmd_download_pm,
        "download-5m": cmd_download_5m,
        "backtest": cmd_backtest,
        "backtest-pmb": cmd_backtest_pmb,
        "download-1m": cmd_download_1m,
    }[args.cmd](args)


if __name__ == "__main__":
    main()
