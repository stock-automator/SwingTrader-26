# Spec draft: gap-up open-candle day trade (for A to refine, Gate 1)

Status: REFINED, 2026-11-28. Awaiting A's Gate 1 OK before code.

## Idea (A's words)

Each morning premarket, shortlist the top 5 gap-up stocks with high relative
volume from `config/universe.json` (S&P 500 + Nasdaq-100). Trade long or short
off the close of the first 5-minute candle, and as a variant the first
15-minute candle. Stop at the candle's low (high for shorts). Targets 2:1 and 3:1.

## How it differs from the gap-and-go test that found no edge (docs/gap-and-go.md)

| | Gap-and-go (2026-11-23) | This spec |
|---|---|---|
| Gaps | up and down, ≥2% | **up only** |
| Ranking | gap × first-bar RVOL, top 3 at 09:35 | gap × **premarket** RVOL, top 5 before 09:30 |
| Direction | long gap-ups, short gap-downs | long or short a gap-up, from the first candle's colour |
| Opening range | 5-min only | 5-min **and 15-min** |
| Entry | break of range high/low before 11:00 | close of the first candle (or break, see Q4) |
| Target | 2R | 2R **and 3R** |

The overlap is large: gap-and-go long-on-gap-up with a 5-min range and 2R
lost 53% in build (2016-2022, expectancy -0.05R). So the honest prior is "no
edge". The genuinely new parts are the premarket RVOL filter, the fade
(short) of gap-ups that open red, the 15-min range and the close entry.

## Reuse

- 5-min SIP bars for every ≥1.6% gap day since 2016 already exist
  (`data/intraday/gap_bars/`, 503 tickers). The 15-min candle is built from
  three 5-min bars, so no new download for it.
- `backend/app/quant/intraday/`: candidate finder, trade simulator, portfolio
  (slots, PDT, whole shares, slippage) and the build/test report all carry over.
- **New download needed only for premarket RVOL**: Alpaca SIP 04:00-09:30
  bars on candidate days (est. similar to last time, ~30 min, 3,000 requests).

## Rules (answers from the trader review, 2026-11-28; awaiting A's Gate 1 OK)

1. Gap: open / prev close - 1 ≥ **3%**, open ≥ $5, 20-day ADV ≥ 1M shares,
   premarket volume (04:00-09:25) ≥ **100k shares**.
2. RVOL: premarket volume ÷ mean premarket volume of the 20 prior sessions,
   ≥ 2x. Rank by RVOL, ties by gap. Top 5. Needs the new premarket download.
3. Direction: first candle green → long; red → short (the fade); doji
   (|close-open| < 0.1% of price) → skip. Long and short reported separately.
4. Entry: **break of the candle high (long) / low (short)** before 11:00, filled
   at the level or the bar's open if it gaps through, plus slippage.
   Variant: entry at the candle close (next bar's open).
5. Stop: candle low (long) / high (short). Skip if risk < 0.2% or > 3% of price.
6. Targets: 2R and 3R as separate runs (no scaling out).
7. Exit: target, stop, or 15:55 close. Variant: 11:30 time stop. A bar
   touching both stop and target counts as the stop.
8. Sizing: $10k start, 1% of equity at risk per trade, 25% notional cap per
   name, whole shares, max 5 open at once, flat every night. **No PDT limit**
   (Trading 212, non-US account).
9. Costs: 0.05% slippage per side, 0.10% stress rerun; report break-even cost.
   Shorts flagged for borrow; SSR not modelled (gap-ups rarely trigger it).
10. Periods: build 2016-2022, test 2023-2026-11-20, rules frozen before test.
    Benchmark: SPY total return and exposure-matched SPY.
11. Pass bar (paper only until met): positive expectancy after costs in build
    AND test, beats exposure-matched SPY in test, ≥100 test trades.

## Primary test vs sensitivity checks

All variants: 2 candles × 2 entries × 2 targets × 2 exits × 2 directions = 32
rows. With that many, a couple will look good by chance. So one combination
is pre-registered as **primary**: 5-min candle, break entry, 2R, 15:55 exit,
long and short each judged on its own. The other rows are sensitivity checks
and can't "pass" alone. A variant only counts if it wins in build too, and
then it's confirmed in test.

Tier: standard (one build + one review). Backtest only, no orders.

## Data storage and catalogue (A's request, 2026-11-28)

- Every download is kept: premarket bars go to `data/intraday/premarket_bars/<TICKER>.parquet`
  (04:00-09:30, SIP, split-adjusted), resumable, never re-fetched when present.
- New `data/CATALOG.md`, written by a script from the files on disk (not by hand,
  so it can't drift): dataset, source, bar size, session, tickers, date range,
  row count, adjustment, path, which script made it, and known gaps. Today's
  sets: daily `raw`/`raw_pit`/`raw_broad`/`raw_etf`, 5-min `gap_bars`, SPY 30-min,
  EDGAR earnings `events.parquet`, `sp500_membership.csv`.
- Known limit to record: `gap_bars` holds only days with a ≥1.6% gap, not
  every day, so it can't serve a strategy that needs normal days.
- Any future strategy checks the catalogue first and downloads only what's missing.

## Proposed additions (not approved; A to choose)

Data for all of these is already on disk except where noted.

| # | Proposal | My view |
|---|---|---|
| P1 | Tag earnings-day gaps (EDGAR `events.parquet`, 32k filings) and report them separately | **Yes.** Report only, not a filter. Earnings gaps and news-less gaps behave differently. |
| P2 | VWAP filter: long only above VWAP, short only below | **Variant only.** With a break entry before 11:00 it mostly repeats the candle colour. |
| P3 | Market filter: skip longs when SPY gaps down / is weak at the open | **Yes, as a variant.** Uses SPY's own open gap. No ES/premarket SPY on disk, so it'd need a download. |
| P4 | Out-of-sample holdout 2023+, settings chosen on 2016-2022 | **Already in** rule 10. |
| P5 | Survivorship-safe universe: point-in-time S&P 500 (`config/sp500_membership.csv`, 724 names since 2015) | **Yes** for the S&P part. Removed names need intraday bars too (extra download; may be partial). Nasdaq-100 history isn't on disk. |
| P6 | Max 2-3 concurrent trades instead of 5 | **Yes, 3.** Five 1% bets on one gap-up morning are largely one correlated bet. |

My own addition: P7, rank by **gap relative to SPY's gap** (a 3% gap on a +2% market day
isn't news). Cheap, uses data on disk.

Every filter added after seeing results is a new test, so I'd fix P1, P5, P6 and P7 into
the primary now and keep P2/P3 as variants.

## Gate 1 (2026-11-28)

A approved the spec with P1-P6 ("Yes please" in the project chat). As built:
primary = 5-min candle, break entry, 2R, 15:55 exit, RVOL rank, point-in-time
S&P 500 universe, max 3 open; long and short judged separately. VWAP (P2),
market filter (P3), gap-minus-SPY ranking (P7) and today's universe.json (the
survivorship-biased comparison) run on the primary only, as variants.
Nasdaq-100-only names are in the comparison but not the primary (no Nasdaq-100
membership history).

Data, as built: full-day 30-minute bars were ~6 h from Alpaca, so premarket
bars are fetched as 5-minute bars, 04:00-09:30, one request per session for
all 739 symbols (~1 s each). Gaps use Alpaca split-adjusted daily closes so
prices and volumes share one basis. See docs/data-catalog.md.
