#!/usr/bin/env python3
"""
Write `docs/data-catalog.md` from the data cached on disk.

    python scripts/data_catalog.py

Add a `Dataset` entry here whenever a script creates a new dataset.
"""

from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.data.catalog import (  # noqa: E402
    Dataset,
    dataset_stats,
    render_catalog,
)

D = Path("data")
DATASETS = [
    Dataset(
        "daily",
        D / "raw",
        "Daily OHLCV + Adj Close, universe.json (S&P 500 + " "Nasdaq-100) plus SPY",
        "Yahoo (yfinance)",
        "1 day",
        "regular",
        "split; Adj Close also dividends",
        "backend ParquetSyncManager",
        "Some spin-off adjustments differ from Alpaca's split-only bars. "
        "Partly tracked in git.",
    ),
    Dataset(
        "daily_pit",
        D / "raw_pit",
        "Daily OHLCV of past S&P 500 members " "(for survivorship-safe tests)",
        "Alpaca",
        "1 day",
        "regular",
        "split + " "dividend (Adj Close = Close)",
        "scripts/fetch_pit_prices.py",
        "19 of 221 removed members have no bars.",
    ),
    Dataset(
        "daily_broad",
        D / "raw_broad",
        "Daily OHLCV, all US listed common " "stocks (small/mid-cap work)",
        "Alpaca SIP",
        "1 day",
        "regular",
        "all (split + " "dividend); `--unadjusted` = traded prices",
        "scripts/run_smallcap.py download",
        "`_` files hold assets, status " "and EDGAR classes.",
    ),
    Dataset(
        "daily_etf",
        D / "raw_etf",
        "Daily OHLCV of sector ETFs and SPY " "(ETF tests)",
        "Alpaca SIP",
        "1 day",
        "regular",
        "all (split + " "dividend)",
        "scripts/run_etf_strategies.py",
        "ETFs only.",
    ),
    Dataset(
        "gap_bars_5m",
        D / "intraday" / "gap_bars",
        "5-minute bars on gap "
        "days only (abs open gap >= 1.6%, ADV >= 1M), universe.json",
        "Alpaca SIP",
        "5 min",
        "regular 09:30-16:00",
        "split",
        "scripts/gap_and_go.py download",
        "Gap days only: not usable for strategies that need " "normal days.",
    ),
    Dataset(
        "daily_split",
        D / "intraday" / "daily_split",
        "Daily OHLCV, "
        "universe.json + every S&P 500 member since 2015-12 (same basis as "
        "Alpaca intraday bars)",
        "Alpaca SIP",
        "1 day",
        "regular",
        "split",
        "scripts/open_candle.py download-daily",
        "Split-only: no dividend "
        "adjustment. Empty file = Alpaca has no bars for that symbol.",
    ),
    Dataset(
        "premarket_5m",
        D / "intraday" / "premarket_5m",
        "5-minute "
        "premarket bars, every session, universe.json + every S&P 500 member "
        "since 2015-12",
        "Alpaca SIP",
        "5 min",
        "premarket 04:00-09:30",
        "split",
        "scripts/open_candle.py download-pm",
        "A missing bar means "
        "no trades in those 5 minutes; early years have fewer bars.",
    ),
    Dataset(
        "shortlist_bars_5m",
        D / "intraday" / "shortlist_bars",
        "5-minute " "bars for open-candle shortlist days missing from gap_bars_5m",
        "Alpaca SIP",
        "5 min",
        "regular 09:30-16:00",
        "split",
        "scripts/open_candle.py download-5m",
        "Read together with " "gap_bars_5m; only shortlisted ticker-days.",
    ),
    Dataset(
        "shortlist_bars_1m",
        D / "intraday" / "shortlist_bars_1m",
        "1-minute bars for the large-cap gap-up shortlist days (point-in-time "
        "S&P 500, RVOL rank)",
        "Alpaca SIP",
        "1 min",
        "regular 09:30-16:00",
        "split",
        "scripts/open_candle.py download-1m",
        "Shortlisted days only.",
    ),
    Dataset(
        "smallcap_premarket_5m",
        D / "intraday" / "smallcap_premarket_5m",
        "5-minute premarket bars of small/mid-cap common stocks (raw_broad, "
        "active and delisted) on earnings gap-up days and their 20 prior sessions",
        "Alpaca SIP",
        "5 min",
        "premarket 04:00-09:30",
        "all (split + dividend)",
        "scripts/earnings_gap_smallcap.py download-pm",
        "Only event windows, not every session.",
    ),
    Dataset(
        "smallcap_bars_5m",
        D / "intraday" / "smallcap_bars",
        "5-minute bars of small/mid caps on shortlisted earnings gap-up days",
        "Alpaca SIP",
        "5 min",
        "regular 09:30-16:00",
        "all (split + dividend)",
        "scripts/earnings_gap_smallcap.py download-5m",
        "Shortlisted days only.",
    ),
    Dataset(
        "spy_30m_ext",
        D / "intraday" / "spy",
        "SPY 30-minute bars, one file " "per year (+ trading calendar)",
        "Alpaca SIP",
        "30 min",
        "extended 04:00-20:00",
        "all (split + dividend)",
        "scripts/run_etf_strategies.py",
        "SPY only.",
        pattern="spy_30min_*.parquet",
    ),
    Dataset(
        "earnings_events",
        D / "edgar" / "events.parquet",
        "Earnings 8-K "
        "filings: ticker, accepted time, day 0 (first session that can "
        "react)",
        "SEC EDGAR",
        "event",
        "-",
        "-",
        "scripts/run_earnings_drift.py",
        "8-K item 2.02 only; Nasdaq-100-only names partly covered.",
        date_column="day0",
    ),
    Dataset(
        "sp500_membership",
        Path("config") / "sp500_membership.csv",
        "S&P 500 members at each month end since 2015-12",
        "Wikipedia " "change log",
        "month",
        "-",
        "-",
        "scripts/build_sp500_membership.py",
        "No Nasdaq-100 history.",
        date_column="date",
    ),
]


def main() -> None:
    items = [
        (d, dataset_stats(ROOT / d.path, d.date_column, d.pattern)) for d in DATASETS
    ]
    out = ROOT / "docs" / "data-catalog.md"
    out.write_text(render_catalog(items, generated=dt.date.today().isoformat()))
    print(out.read_text())


if __name__ == "__main__":
    main()
