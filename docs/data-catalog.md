# Data catalogue

Generated 2026-11-28 by `scripts/data_catalog.py` from the files on disk.
Check here before downloading anything: reuse what exists, fetch only
what is missing, and rerun the script after any download.

| Dataset | What | Source | Bar | Session | Adjustment | Files | Rows | From | To | MB | Path | Made by |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| daily | Daily OHLCV + Adj Close, universe.json (S&P 500 + Nasdaq-100) plus SPY | Yahoo (yfinance) | 1 day | regular | split; Adj Close also dividends | 543 | 1,549,745 | 2015-01-01 | 2026-11-26 | 75.9 | `data/raw` | `backend ParquetSyncManager` |
| daily_pit | Daily OHLCV of past S&P 500 members (for survivorship-safe tests) | Alpaca | 1 day | regular | split + dividend (Adj Close = Close) | 202 | 366,251 | 2015-01-02 | 2026-11-23 | 15.4 | `data/raw_pit` | `scripts/fetch_pit_prices.py` |
| daily_broad | Daily OHLCV, all US listed common stocks (small/mid-cap work) | Alpaca SIP | 1 day | regular | all (split + dividend); `--unadjusted` = traded prices | 7244 | 12,906,884 | 2016-01-04 | 2026-11-23 | 496.9 | `data/raw_broad` | `scripts/run_smallcap.py download` |
| daily_etf | Daily OHLCV of sector ETFs and SPY (ETF tests) | Alpaca SIP | 1 day | regular | all (split + dividend) | 22 | 59,639 | 2016-01-04 | 2026-11-23 | 2.1 | `data/raw_etf` | `scripts/run_etf_strategies.py` |
| gap_bars_5m | 5-minute bars on gap days only (abs open gap >= 1.6%, ADV >= 1M), universe.json | Alpaca SIP | 5 min | regular 09:30-16:00 | split | 503 | 8,261,927 | 2016-01-04 | 2026-11-20 | 254.1 | `data/intraday/gap_bars` | `scripts/gap_and_go.py download` |
| daily_split | Daily OHLCV, universe.json + every S&P 500 member since 2015-12 (same basis as Alpaca intraday bars) | Alpaca SIP | 1 day | regular | split | 739 | 1,769,310 | 2016-01-04 | 2026-11-27 | 67.8 | `data/intraday/daily_split` | `scripts/open_candle.py download-daily` |
| premarket_5m | 5-minute premarket bars, every session, universe.json + every S&P 500 member since 2015-12 | Alpaca SIP | 5 min | premarket 04:00-09:30 | split | 731 | 10,022,159 | 2016-01-04 | 2026-11-25 | 258.6 | `data/intraday/premarket_5m` | `scripts/open_candle.py download-pm` |
| shortlist_bars_5m | 5-minute bars for open-candle shortlist days missing from gap_bars_5m | Alpaca SIP | 5 min | regular 09:30-16:00 | split | 157 | 48,546 | 2016-02-02 | 2026-11-25 | 2.4 | `data/intraday/shortlist_bars` | `scripts/open_candle.py download-5m` |
| shortlist_bars_1m | 1-minute bars for the large-cap gap-up shortlist days (point-in-time S&P 500, RVOL rank) | Alpaca SIP | 1 min | regular 09:30-16:00 | split | 438 | 1,297,004 | 2016-02-02 | 2026-11-25 | 42.1 | `data/intraday/shortlist_bars_1m` | `scripts/open_candle.py download-1m` |
| smallcap_premarket_5m | 5-minute premarket bars of small/mid-cap common stocks (raw_broad, active and delisted) on earnings gap-up days and their 20 prior sessions | Alpaca SIP | 5 min | premarket 04:00-09:30 | all (split + dividend) | 1218 | 923,329 | 2016-01-04 | 2026-11-23 | 31.6 | `data/intraday/smallcap_premarket_5m` | `scripts/earnings_gap_smallcap.py download-pm` |
| smallcap_bars_5m | 5-minute bars of small/mid caps on shortlisted earnings gap-up days | Alpaca SIP | 5 min | regular 09:30-16:00 | all (split + dividend) | 501 | 112,994 | 2016-02-04 | 2026-11-23 | 6.3 | `data/intraday/smallcap_bars` | `scripts/earnings_gap_smallcap.py download-5m` |
| spy_30m_ext | SPY 30-minute bars, one file per year (+ trading calendar) | Alpaca SIP | 30 min | extended 04:00-20:00 | all (split + dividend) | 11 | 86,089 | 2016-01-04 | 2026-11-23 | 2.7 | `data/intraday/spy` | `scripts/run_etf_strategies.py` |
| earnings_events | Earnings 8-K filings: ticker, accepted time, day 0 (first session that can react) | SEC EDGAR | event | - | - | 1 | 32,232 | 2015-01-07 | 2026-11-23 | 0.5 | `data/edgar/events.parquet` | `scripts/run_earnings_drift.py` |
| sp500_membership | S&P 500 members at each month end since 2015-12 | Wikipedia change log | month | - | - | 1 | 66,547 | 2015-12-31 | 2026-11-24 | 1.0 | `config/sp500_membership.csv` | `scripts/build_sp500_membership.py` |

## Known limits

- **daily**: Some spin-off adjustments differ from Alpaca's split-only bars. Partly tracked in git.
- **daily_pit**: 19 of 221 removed members have no bars.
- **daily_broad**: `_` files hold assets, status and EDGAR classes.
- **daily_etf**: ETFs only.
- **gap_bars_5m**: Gap days only: not usable for strategies that need normal days.
- **daily_split**: Split-only: no dividend adjustment. Empty file = Alpaca has no bars for that symbol.
- **premarket_5m**: A missing bar means no trades in those 5 minutes; early years have fewer bars.
- **shortlist_bars_5m**: Read together with gap_bars_5m; only shortlisted ticker-days.
- **shortlist_bars_1m**: Shortlisted days only.
- **smallcap_premarket_5m**: Only event windows, not every session.
- **smallcap_bars_5m**: Shortlisted days only.
- **spy_30m_ext**: SPY only.
- **earnings_events**: 8-K item 2.02 only; Nasdaq-100-only names partly covered.
- **sp500_membership**: No Nasdaq-100 history.
