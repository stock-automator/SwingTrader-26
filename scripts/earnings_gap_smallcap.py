#!/usr/bin/env python3
"""
Earnings-day gap-ups in small/mid caps (pre-registered in
docs/specs/pm-breakout-spec.md, part B1).

    python scripts/earnings_gap_smallcap.py download-pm   # ~1 request a session
    python scripts/earnings_gap_smallcap.py download-5m   # shortlist days only
    python scripts/earnings_gap_smallcap.py backtest

Universe: EDGAR-classified common stocks in `data/raw_broad` (active and
delisted) minus every large-cap symbol of scripts/open_candle.py. Event days:
earnings day 0 from `data/raw_broad/_events.parquet` with an adjusted open
gap >= 2%, a traded open >= $5 and ADV >= 1M (a pre-screen; the shortlist
then applies the spec's premarket rules). Premarket 5-minute bars are fetched
for each event day and its 20 prior sessions into
`data/intraday/smallcap_premarket_5m/`, and regular 5-minute bars for
shortlisted days into `data/intraday/smallcap_bars/`, all-adjusted to
match `raw_broad`. Writes `data/reports/earnings_gap_smallcap.json`.
"""

from __future__ import annotations

import argparse
import datetime as dt
import functools
import json
import logging
import sys
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT, ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import pandas as pd  # noqa: E402
from open_candle import (  # noqa: E402
    NY,
    PRIMARY,
    REQUESTS_PER_MIN,
    SPLIT,
    all_symbols,
    alpaca_client,
    bars_request,
    grid,
    period_metrics,
    sessions,
    spy_daily,
    to_markdown,
)

from backend.app.quant.intraday.downloader import (  # noqa: E402
    RateLimiter,
    consolidate,
    download_dates,
)
from backend.app.quant.intraday.open_candle import (  # noqa: E402
    ShortlistParams,
    shortlist,
    simulate_open_candle,
)
from backend.app.quant.intraday.premarket import (  # noqa: E402
    premarket_features,
    premarket_only,
)
from backend.app.quant.smallcap import segment_age  # noqa: E402

BROAD = ROOT / "data" / "raw_broad"
UNADJ = BROAD / "unadjusted"
INTRADAY = ROOT / "data" / "intraday"
PM = INTRADAY / "smallcap_premarket_5m"
PM_STAGING = INTRADAY / "_staging_smallcap_pm"
BARS = INTRADAY / "smallcap_bars"
BARS_STAGING = INTRADAY / "_staging_smallcap_5m"
REPORT = ROOT / "data" / "reports" / "earnings_gap_smallcap.json"
LOOKBACK = 20

log = logging.getLogger("earnings_gap_smallcap")


def load(path: Path) -> pd.DataFrame | None:
    if not path.exists():
        return None
    df = pd.read_parquet(path)
    df = df[~df.index.duplicated(keep="last")].sort_index()
    return df if len(df) else None


@functools.lru_cache(maxsize=1)
def events() -> pd.DataFrame:
    """Pre-screened event days with their daily features."""
    classified = pd.read_csv(BROAD / "_classified.csv")
    common = set(classified.loc[classified["common"] == True, "ticker"])  # noqa: E712
    tickers = common - set(all_symbols())
    ev = pd.read_parquet(BROAD / "_events.parquet")
    ev = ev[ev["ticker"].isin(tickers)]
    days = sessions()
    rows = []
    for t, g in ev.groupby("ticker"):
        d, raw = load(BROAD / f"{t}.parquet"), load(UNADJ / f"{t}.parquet")
        if d is None:
            continue
        d = d.reindex(d.index.intersection(days))
        if len(d) <= LOOKBACK:
            continue
        gap = d["Open"] / d["Close"].shift(1) - 1
        adv = d["Volume"].shift(1).rolling(LOOKBACK).mean()
        age = segment_age(d[["Close"]])["Close"]
        traded = raw["Open"].reindex(d.index) if raw is not None else d["Open"]
        for d0 in pd.to_datetime(g["day0"]).unique():
            if d0 not in d.index:
                continue
            ok = (
                gap[d0] >= 0.02
                and adv[d0] >= 1e6
                and traded[d0] >= 5
                and age[d0] > LOOKBACK
            )
            if ok:
                i = d.index.get_loc(d0)
                rows.append(
                    {
                        "ticker": t,
                        "date": d0,
                        "window": list(d.index.take(range(i - LOOKBACK, i + 1))),
                        "traded_open": float(traded[d0]),
                        "daily_open": float(d["Open"][d0]),
                        "adv20": float(adv[d0]),
                    }
                )
    out = pd.DataFrame(rows)
    log.info("%d events on %d tickers", len(out), out["ticker"].nunique())
    return out


def fetcher(start: str, end: str):
    from alpaca.data.timeframe import TimeFrame, TimeFrameUnit

    client = alpaca_client()

    def fetch(symbols: list[str], day: dt.date) -> pd.DataFrame:
        a = pd.Timestamp(f"{day} {start}", tz=NY)
        b = pd.Timestamp(f"{day} {end}", tz=NY)
        tf = TimeFrame(5, TimeFrameUnit.Minute)
        return bars_request(client, symbols, tf, a, b, adjustment="all")

    return fetch


def cmd_download_pm(args: argparse.Namespace) -> None:
    plan: dict[dt.date, set[str]] = {}
    for r in events().itertuples(index=False):
        for d in r.window:
            plan.setdefault(d.date(), set()).add(r.ticker)
    log.info("%d sessions, %d ticker-days", len(plan), sum(map(len, plan.values())))
    stats = download_dates(
        fetcher("04:00", "09:30"),
        {d: sorted(s) for d, s in plan.items()},
        PM_STAGING,
        chunk=800,
        limiter=RateLimiter(REQUESTS_PER_MIN),
        session=premarket_only,
    )
    log.info("download %s", stats)
    rows = consolidate(PM_STAGING, PM)
    log.info("wrote %d tickers, %d bars", len(rows), sum(rows.values()))


@functools.lru_cache(maxsize=1)
def candidates() -> pd.DataFrame:
    spy = spy_daily()
    spy_gap = (spy["Open"] / spy["Close"].shift(1) - 1).rename("spy_gap")
    ev = events()
    frames = []
    for t, g in ev.groupby("ticker"):
        pm = load(PM / f"{t}.parquet")
        if pm is None:
            continue
        d = load(BROAD / f"{t}.parquet")
        for r in g.itertuples(index=False):
            daily = d.reindex(pd.DatetimeIndex(r.window))
            f = premarket_features(pm, daily, lookback=LOOKBACK, min_periods=15)
            row = f.loc[r.date].to_dict()
            row.update(
                ticker=t,
                date=r.date,
                adv20=r.adv20,
                daily_open=r.daily_open,
                member=True,
            )
            frames.append(row)
    c = pd.DataFrame(frames).merge(
        spy_gap, left_on="date", right_index=True, how="left"
    )
    # The $5 test is on traded prices: scale the adjusted premarket price.
    ratio = ev.set_index(["ticker", "date"])
    key = list(zip(c["ticker"], c["date"]))
    traded = ratio["traded_open"].reindex(key).to_numpy()
    adj = ratio["daily_open"].reindex(key).to_numpy()
    c["pm_last"] = c["pm_last"] * traded / adj
    return c


def shortlisted() -> pd.DataFrame:
    return shortlist(candidates(), ShortlistParams())


def cmd_download_5m(args: argparse.Namespace) -> None:
    sl = shortlisted()
    plan: dict[dt.date, list[str]] = {}
    for r in sl.itertuples(index=False):
        plan.setdefault(r.date.date(), []).append(r.ticker)
    log.info("%d shortlist ticker-days on %d sessions", len(sl), len(plan))
    stats = download_dates(
        fetcher("09:30", "16:00"),
        plan,
        BARS_STAGING,
        limiter=RateLimiter(REQUESTS_PER_MIN),
    )
    log.info("download %s", stats)
    rows = consolidate(BARS_STAGING, BARS)
    log.info("wrote %d tickers, %d bars", len(rows), sum(rows.values()))


def simulate(sl: pd.DataFrame, p) -> pd.DataFrame:
    rows = []
    for t, g in sl.groupby("ticker"):
        bars = load(BARS / f"{t}.parquet")
        days = {}
        if bars is not None:
            bars.index = bars.index.tz_convert(NY)
            days = dict(list(bars.groupby(bars.index.tz_localize(None).normalize())))
        for r in g.itertuples(index=False):
            base = {
                "date": r.date,
                "ticker": t,
                "spy_gap": r.spy_gap,
                "pm_gap": r.pm_gap,
                "pm_rvol": r.pm_rvol,
            }
            day = days.get(r.date)
            if day is None:
                rows.append({**base, "status": "no_bars"})
            else:
                rows.append({**base, **simulate_open_candle(day, p, r.daily_open)})
    return pd.DataFrame(rows)


def cmd_backtest(args: argparse.Namespace) -> None:
    spy_close = spy_daily()["Adj Close"].astype(float)
    days = sessions()
    periods = {"build": days[days < SPLIT], "test": days[days >= SPLIT]}
    sl = shortlisted()
    p0 = grid()[PRIMARY]
    s = simulate(sl, p0)
    out = {
        "events": int(len(events())),
        "candidates": int(len(candidates())),
        "shortlist_rows": int(len(sl)),
        "status_counts": s["status"].value_counts().to_dict(),
        "grid": [],
        "filters": [],
        "costs": [],
        "earnings": [],
    }
    for period, ds in periods.items():
        for d in ("long", "short"):
            m = period_metrics(s, ds, spy_close, d)
            out["grid"].append(
                {"config": PRIMARY, "period": period, "direction": d, **m}
            )
    for slip in (0.0, 0.0005, 0.001, 0.002):
        x = simulate(sl, replace(p0, slippage=slip))
        for period, ds in periods.items():
            for d in ("long", "short"):
                m = period_metrics(x, ds, spy_close, d)
                out["costs"].append(
                    {"slippage": slip, "period": period, "direction": d, **m}
                )
    REPORT.write_text(json.dumps(out, indent=2, default=str))
    print(
        json.dumps(
            {
                k: out[k]
                for k in ("events", "candidates", "shortlist_rows", "status_counts")
            },
            indent=2,
            default=str,
        )
    )
    md = to_markdown(out)
    print(md[: md.index("### Earnings-day")] if "### Earnings-day" in md else md)


def main() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("download-pm", "download-5m", "backtest"):
        sub.add_parser(name)
    args = ap.parse_args()
    {
        "download-pm": cmd_download_pm,
        "download-5m": cmd_download_5m,
        "backtest": cmd_backtest,
    }[args.cmd](args)


if __name__ == "__main__":
    main()
