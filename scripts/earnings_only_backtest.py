#!/usr/bin/env python3
"""
Earnings-only gap-up portfolio backtest: the forward test's exact rules
(docs/specs/earnings-gap-forward-spec.md) on 2016-2026 large caps.

    python scripts/earnings_only_backtest.py download   # missing 5m/1m days
    python scripts/earnings_only_backtest.py run

Shortlist: the open-candle shortlist rules, restricted to earnings day 0
(EDGAR 8-K item 2.02, `data/edgar/events.parquet`) BEFORE ranking, top 5 by
RVOL, point-in-time S&P 500 (and today's universe as a biased comparison).
Trade: 5-minute open candle, break entry, 2R, 15:55, one portfolio holding
longs and shorts (as the forward journal does), plus each side alone.
This is not an out-of-sample test: the earnings split was found in these
years. Writes `data/reports/earnings_only.json`.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import sys
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT, ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from open_candle import (  # noqa: E402
    BARS_1M,
    BARS_1M_STAGING,
    EVENTS,
    PRIMARY,
    REQUESTS_PER_MIN,
    SL_BARS,
    SL_STAGING,
    SPLIT,
    bars_index,
    candidates,
    grid,
    regular_fetcher,
    sessions,
    simulate_all,
    spy_daily,
)

from backend.app.quant.intraday.downloader import (  # noqa: E402
    RateLimiter,
    consolidate,
    download_dates,
)
from backend.app.quant.intraday.open_candle import (  # noqa: E402
    ShortlistParams,
    exposure_matched_spy,
    run_oc_portfolio,
    shortlist,
)
from backend.app.quant.intraday.portfolio import summarize  # noqa: E402

REPORT = ROOT / "data" / "reports" / "earnings_only.json"
log = logging.getLogger("earnings_only")


def earnings_shortlist(universe: str) -> pd.DataFrame:
    c = candidates().copy()
    ev = pd.read_parquet(EVENTS)
    earn = set(zip(ev["ticker"], pd.to_datetime(ev["day0"])))
    flag = np.array([(t, d) in earn for t, d in zip(c["ticker"], c["date"])])
    c["member"] = c[f"member_{universe}"] & flag
    return shortlist(c, ShortlistParams())


def cmd_download(args) -> None:
    sl = pd.concat([earnings_shortlist(u) for u in ("pit", "current")])
    pairs = sl[["date", "ticker"]].drop_duplicates()
    have = bars_index()
    plan5: dict[dt.date, list[str]] = {}
    plan1: dict[dt.date, list[str]] = {}
    for r in pairs.itertuples(index=False):
        if (r.ticker, r.date) not in have:
            plan5.setdefault(r.date.date(), []).append(r.ticker)
        plan1.setdefault(r.date.date(), []).append(r.ticker)
    log.info("%d ticker-days; %d sessions need 5m bars", len(pairs), len(plan5))
    lim = RateLimiter(REQUESTS_PER_MIN)
    log.info(
        "5m %s", download_dates(regular_fetcher(5), plan5, SL_STAGING, limiter=lim)
    )
    consolidate(SL_STAGING, SL_BARS)
    log.info(
        "1m %s", download_dates(regular_fetcher(1), plan1, BARS_1M_STAGING, limiter=lim)
    )
    consolidate(BARS_1M_STAGING, BARS_1M)


def metrics(s: pd.DataFrame, days, dirs) -> dict:
    res = run_oc_portfolio(s[s["date"].isin(days)], days, directions=dirs)
    spy = spy_daily()
    close = spy["Adj Close"].astype(float)
    prior = close[close.index < days[0]].iloc[-1:]
    m = summarize(res, pd.concat([prior, close.reindex(days)]))
    oc = spy[["Open", "Close"]].astype(float)
    matched = exposure_matched_spy(oc, res.exposure, res.start_equity)
    m["spy_matched_return"] = float(matched.iloc[-1] / res.start_equity - 1)
    m["avg_exposure"] = float(res.exposure.mean())
    t = res.trades
    r = t["r_multiple"].astype(float)
    m["t_stat"] = float(r.mean() / r.std() * np.sqrt(len(r))) if len(r) > 2 else np.nan
    m["trades_per_year"] = len(t) / max((days[-1] - days[0]).days / 365.25, 1e-9)
    yearly = res.equity.groupby(res.equity.index.year).last()
    start = yearly.shift(1).fillna(res.start_equity)
    m["yearly"] = {int(y): float(v) for y, v in (yearly / start - 1).items()}
    if len(t) > 3:  # without the 3 largest winners (R): is it a few outliers?
        top = r.nlargest(3)
        m["exp_r_ex_top3"] = float(r.drop(top.index).mean())
    m["exit_reasons"] = t["exit_reason"].value_counts().to_dict() if len(t) else {}
    return m


def cmd_run(args) -> None:
    days = sessions()
    periods = {"build": days[days < SPLIT], "test": days[days >= SPLIT], "all": days}
    p0 = grid()[PRIMARY]
    out: dict = {"rows": []}
    sl = earnings_shortlist("pit")
    out["shortlist_rows"] = int(len(sl))
    runs = {
        "primary": simulate_all(sl, {"x": p0})["x"],
        "slip_0.10": simulate_all(sl, {"x": replace(p0, slippage=0.001)})["x"],
        "slip_0.20": simulate_all(sl, {"x": replace(p0, slippage=0.002)})["x"],
        "bars_1m": simulate_all(sl, {"x": replace(p0, bar_minutes=1)}, dirs=(BARS_1M,))[
            "x"
        ],
        "current_universe": simulate_all(earnings_shortlist("current"), {"x": p0})["x"],
    }
    out["status_counts"] = runs["primary"]["status"].value_counts().to_dict()
    for name, s in runs.items():
        for period, ds in periods.items():
            for side, dirs in (
                ("both", ("long", "short")),
                ("long", ("long",)),
                ("short", ("short",)),
            ):
                m = metrics(s, ds, dirs)
                out["rows"].append({"run": name, "period": period, "side": side, **m})
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(out, indent=2, default=str))
    print(
        json.dumps({k: out[k] for k in ("shortlist_rows", "status_counts")}, indent=2)
    )
    print(
        "| Run | Period | Side | Trades | /yr | Win | Exp R | t | ex-top3 | Total |"
        " Max DD | Sharpe | Exposure | SPY matched | SPY B&H |"
    )
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in out["rows"]:

        def p(x):
            return "n/a" if pd.isna(x) else f"{x * 100:.1f}%"

        def f(x, d=2):
            return "n/a" if pd.isna(x) else f"{x:.{d}f}"

        print(
            f"| {r['run']} | {r['period']} | {r['side']} | {r['trades']} | "
            f"{r['trades_per_year']:.0f} | {p(r['win_rate'])} | "
            f"{f(r['expectancy_r'], 3)} | {f(r['t_stat'])} | "
            f"{f(r.get('exp_r_ex_top3', np.nan), 3)} | {p(r['total_return'])} | "
            f"{p(r['max_drawdown'])} | {f(r['sharpe'])} | "
            f"{p(r.get('avg_exposure', np.nan))} | {p(r['spy_matched_return'])} | "
            f"{p(r['spy_return'])} |"
        )
    for r in out["rows"]:
        if r["run"] == "primary" and r["period"] == "all":
            print(
                r["side"],
                "yearly",
                {y: round(v * 100, 1) for y, v in r["yearly"].items()},
                r["exit_reasons"],
            )


def main() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("download")
    sub.add_parser("run")
    args = ap.parse_args()
    {"download": cmd_download, "run": cmd_run}[args.cmd](args)


if __name__ == "__main__":
    main()
