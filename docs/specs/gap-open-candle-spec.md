# Spec draft: gap-up open-candle day trade (for A to refine, Gate 1)

Status: DRAFT, 2026-11-28. No code until A answers the questions below.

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

## Proposed defaults (pre-registered; change any you disagree with)

1. Gap: open / prev close - 1 ≥ **3%**, open ≥ $5, 20-day ADV ≥ 1M shares.
2. RVOL: premarket volume 04:00-09:25 ÷ mean premarket volume of the 20 prior
   sessions, ≥ **2x**. Rank by RVOL, ties by gap. Top 5. (Fallback if
   premarket history is thin: first-candle volume ÷ (ADV/78).)
3. Direction: first candle closes green → long; red → short; doji (|close-open|
   < 0.1% of price) → skip.
4. Entry: at the first candle's close (next bar's open + slippage).
5. Stop: candle low (long) / high (short). Skip if risk < 0.2% or > 3% of price.
6. Targets: 2R and 3R tested as separate variants (no scaling out).
7. Exit: target, stop, or **15:55 close**; a bar touching both counts as stop.
8. Sizing: $10k start, 1% of equity risked per trade, 25% notional cap per
   name, whole shares, max 5 open at once, flat every night.
9. Costs: 0.05% slippage per side, plus a 0.10% rerun; report break-even cost.
   Shorts flagged for borrow; SSR names (down 10%) can't short on a downtick.
10. Periods: build 2016-2022, test 2023-2026-11-20, rules frozen before test.
    Benchmark: SPY total return and exposure-matched SPY.
11. Pass bar (paper only until met): positive expectancy after costs in build
    AND test, beats exposure-matched SPY in test, ≥100 test trades.

Variants: 2 candles × 2 targets × {long only, short only, both} = 12 rows,
the same count as last time, so one lucky row is chance (say so in the report).

## Questions for A

1. **Gap threshold**: 3% (fewer, stronger gaps) or 2% (like last time)?
2. **RVOL**: premarket-volume RVOL (new download, closer to how you'd scan
   live) or first-candle RVOL (no download, but ranks after the open)?
3. **Direction on a gap-up**: short when the first candle is red (a fade), or
   long-only?
4. **Entry**: close of the first candle (your wording), or the break of its
   high/low (what failed last time)? I suggest close, with break as a check.
5. **Account size / PDT**: $10k with the 3-day-trades-per-5-days rule, or
   assume ≥$25k (no PDT limit)? With PDT, 5 picks a day can't all be traded.
6. **Exit**: 15:55 flat, or an earlier time stop (e.g. 11:30 if neither hit)?
7. **Costs**: 0.05%/side OK, with a 0.10% stress rerun?
8. **Tier**: this is strategy math, which our process calls "full". Fine to
   run it as standard (one build + one review) since it's a backtest only,
   no orders?
