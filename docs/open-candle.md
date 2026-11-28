# Gap-up open-candle day trade (2026-11-28)

Spec: `docs/specs/gap-open-candle-spec.md` (Gate 1 approved by A). Code:
`backend/app/quant/intraday/open_candle.py`, `premarket.py`; script:
`scripts/open_candle.py`; tests: `tests/test_open_candle.py`,
`tests/test_premarket.py`. Raw numbers: `data/reports/open_candle.json`.
Data used is listed in `docs/data-catalog.md`.

## Verdict

**No tradeable edge. Paper only.** Shorting a gap-up whose first 5-minute
candle closes red (the primary short) made +11.6% in build (2016-2022) and
+12.3% in test (2023 to 2026-11-25). It cleared the pre-registered bar at
0.05% slippage: positive expectancy in both periods, ahead of exposure-matched
SPY, and more than 100 test trades. But the edge is too small to trust:

- It is not statistically significant. Expectancy was 0.079R in build
  (t = 1.3) and 0.045R in test (t = 0.8). Two of the four test years lost money.
- It disappears at 0.10% slippage per side (-0.7% in test). Break-even is
  about 0.10%, which is easy to lose on fast opening breaks.
- The exposure-matched benchmark is long SPY, which lost money on these
  days (-5.3% build, -2.7% test), so for a short book it is an easy bar.
  Short SPY at the same exposure made +5.5% build and +2.7% test; the
  primary short still beats that, but by about 6 and 10 points.
- It is about 3% a year on $10k, while SPY buy-and-hold returned 96.5% over
  the same test period. Average exposure was 5.6%.
- The same rules on today's universe (survivorship-biased) gave +5.3% in test
  and -3.5% in build. The point-in-time names, those later removed from the
  S&P 500, carry part of the short result.

The long side (a gap-up with a green first candle, long on the break of its
high) had no edge: -3.8% in build and -4.0% in test, with expectancy near 0R.

One pattern is worth a separate pre-registered test. **Gap-ups on earnings
days** did better in both directions and both periods, at +0.10 to +0.16R.
Gap-ups with no earnings release were at or below 0R. This came from the P1
tag, which was set as report-only, so it is a hypothesis, not a result. It
needs a fresh out-of-sample check, either paper trading forward or a period
not used here.

## What was tested

- **Shortlist (at 09:30):** premarket gap of at least 3%, measured from the
  last 04:00-09:30 close against the prior regular close. Price of at least
  $5, 20-day ADV of at least 1M, premarket volume of at least 100k, and
  premarket RVOL of at least 2x the mean of the 20 prior sessions. The stock
  must be an S&P 500 member at the last month-end before the day (point in
  time). The top 5 by RVOL are kept. This gave 3,333 ticker-days on 1,615
  sessions, about 2 a day; the cap of 5 dropped names on 100 sessions.
- **First candle:** green means long, red means short, and a body under 0.1%
  is skipped. The stop is the candle's low (long) or high (short). Trades
  where the candle's risk is outside 0.2-3% of price are skipped. That
  removed 987 of 3,333 rows, because gappers often have a wide first candle.
- **Primary:** 5-min candle, entry on a break of its high or low before 11:00,
  2R target, exit at 15:55. Variants: 15-min candle, entry at the candle
  close, 3R target and an 11:30 time stop (16 configs in all). On the primary
  only, also run with the VWAP filter, the SPY open-gap market filter
  (±0.3%), ranking by gap minus SPY's gap, and today's universe.
- **Portfolio:** $10k start, 1% of start-of-day equity at risk, 25% notional
  cap, whole shares, at most 3 positions open at once, flat every night, no
  PDT limit. Slippage is 0.05% per side, with reruns at 0% and 0.10%; no
  commission. Build and test each start at $10k.
- **Benchmarks:** SPY total return (buy and hold), and exposure-matched SPY.
  The matched benchmark is SPY's open-to-close return times the strategy's
  time-weighted exposure that day, so like the strategy it never holds overnight. It uses SPY's full 09:30-16:00
  move, while the strategy is mostly in the market from about 09:35 to 11:00.
- Primary status counts: 1,729 traded, 987 risk outside 0.2-3%, 430 no
  break before 11:00, 181 doji, 6 skipped for an open mismatch over 3%
  between the daily and 5-min data.

## Reading the grid

32 rows per period (16 configs x 2 directions). Only the primary was
pre-registered to pass or fail. Others that look good, such as the 5-min
close entry long in test (+26%, 0.126R), lost money in build (-8.2%), so
they are chance. The VWAP filter improved the short in both periods
(build 0.129R, test 0.075R). It was a pre-agreed variant, but it is still one
of 8 filter rows, so treat it as a hypothesis too.

## Caveats

- No Nasdaq-100 membership history, so Nasdaq-100-only names appear only
  in the today's-universe comparison.
- Shorts assume a borrow at no cost. The uptick rule is not modelled
  (gap-ups rarely trigger it).
- With 5-minute bars, the order of the high and low inside a bar is unknown.
  A bar that touches both stop and target counts as the stop.
- Alpaca's premarket data has fewer bars in early years, which makes RVOL
  noisier before about 2019.
- The gap-minus-SPY ranking and the market filter use SPY's 09:30 open, so
  that shortlist is fixed at the open print, not just before it.
- The spliced-bar filter judges a ticker on its whole history and drops it
  from both periods (as in gap-and-go).
- Risk must be 0.2-3% both as planned and at the real fill; a next-bar open
  beyond the stop is counted as `gap_past_stop` and not traded.
- Tickers reused by another company in Alpaca's history are not checked
  beyond the 3% open-mismatch skip and the spliced-bar filter (11 symbols
  had no data or spliced bars).

## Full tables (script output)

#### Grid, build, long

| Config | Trades | Win | PF | Exp (R) | Total | Max DD | Sharpe | Exposure | SPY matched | SPY B&H |
|---|---|---|---|---|---|---|---|---|---|---|
| 5m-break-2R-1555 **(primary)** | 455 | 43.1% | 0.97 | 0.012 | -3.8% | -19.2% | -0.10 | 3.2% | 9.6% | 112.8% |
| 5m-break-2R-1130 | 455 | 44.2% | 0.87 | -0.037 | -11.5% | -21.4% | -0.45 | 1.2% | 3.2% | 112.8% |
| 5m-break-3R-1555 | 453 | 42.6% | 1.01 | 0.052 | 1.6% | -16.6% | 0.07 | 3.6% | 11.8% | 112.8% |
| 5m-break-3R-1130 | 453 | 43.7% | 0.93 | -0.001 | -6.8% | -18.4% | -0.23 | 1.3% | 3.4% | 112.8% |
| 5m-close-2R-1555 | 652 | 38.5% | 0.94 | -0.032 | -8.2% | -22.8% | -0.23 | 2.7% | 6.4% | 112.8% |
| 5m-close-2R-1130 | 652 | 39.4% | 0.90 | -0.047 | -13.0% | -24.0% | -0.42 | 1.2% | 2.5% | 112.8% |
| 5m-close-3R-1555 | 652 | 35.6% | 0.94 | -0.028 | -9.8% | -24.2% | -0.25 | 3.4% | 9.4% | 112.8% |
| 5m-close-3R-1130 | 652 | 37.0% | 0.89 | -0.052 | -14.4% | -25.0% | -0.44 | 1.4% | 3.0% | 112.8% |
| 15m-break-2R-1555 | 305 | 46.9% | 1.07 | 0.025 | 4.5% | -8.8% | 0.21 | 3.1% | 8.8% | 112.8% |
| 15m-break-2R-1130 | 305 | 45.6% | 0.87 | -0.027 | -6.2% | -11.0% | -0.33 | 0.9% | 2.5% | 112.8% |
| 15m-break-3R-1555 | 305 | 46.6% | 1.05 | 0.017 | 2.8% | -9.2% | 0.13 | 3.2% | 10.8% | 112.8% |
| 15m-break-3R-1130 | 305 | 45.6% | 0.86 | -0.026 | -6.4% | -11.0% | -0.35 | 1.0% | 2.6% | 112.8% |
| 15m-close-2R-1555 | 589 | 42.3% | 0.92 | -0.058 | -9.0% | -16.4% | -0.28 | 4.1% | 11.4% | 112.8% |
| 15m-close-2R-1130 | 589 | 43.5% | 0.87 | -0.067 | -12.6% | -16.8% | -0.48 | 1.5% | 3.1% | 112.8% |
| 15m-close-3R-1555 | 589 | 41.1% | 0.92 | -0.046 | -9.4% | -15.9% | -0.28 | 4.6% | 13.4% | 112.8% |
| 15m-close-3R-1130 | 589 | 43.3% | 0.86 | -0.066 | -13.4% | -17.1% | -0.50 | 1.6% | 3.5% | 112.8% |

#### Grid, build, short

| Config | Trades | Win | PF | Exp (R) | Total | Max DD | Sharpe | Exposure | SPY matched | SPY B&H |
|---|---|---|---|---|---|---|---|---|---|---|
| 5m-break-2R-1555 **(primary)** | 572 | 47.4% | 1.08 | 0.079 | 11.6% | -16.4% | 0.26 | 4.5% | -5.3% | 112.8% |
| 5m-break-2R-1130 | 572 | 49.5% | 1.12 | 0.054 | 12.4% | -6.4% | 0.43 | 1.6% | -1.3% | 112.8% |
| 5m-break-3R-1555 | 572 | 46.5% | 1.12 | 0.095 | 18.2% | -16.0% | 0.37 | 5.0% | -7.8% | 112.8% |
| 5m-break-3R-1130 | 572 | 49.0% | 1.14 | 0.056 | 13.8% | -8.1% | 0.44 | 1.7% | -1.4% | 112.8% |
| 5m-close-2R-1555 | 777 | 42.0% | 1.07 | 0.064 | 12.5% | -11.0% | 0.34 | 3.8% | 1.5% | 112.8% |
| 5m-close-2R-1130 | 777 | 44.7% | 1.07 | 0.051 | 9.7% | -9.3% | 0.30 | 1.6% | 1.1% | 112.8% |
| 5m-close-3R-1555 | 777 | 39.3% | 1.09 | 0.081 | 16.6% | -10.6% | 0.40 | 4.8% | -0.0% | 112.8% |
| 5m-close-3R-1130 | 777 | 42.6% | 1.06 | 0.048 | 8.7% | -9.2% | 0.26 | 1.9% | 0.9% | 112.8% |
| 15m-break-2R-1555 | 336 | 45.2% | 0.78 | -0.063 | -16.0% | -18.9% | -0.41 | 3.4% | -6.3% | 112.8% |
| 15m-break-2R-1130 | 336 | 50.9% | 0.87 | -0.030 | -5.8% | -7.2% | -0.33 | 1.0% | -1.1% | 112.8% |
| 15m-break-3R-1555 | 336 | 44.6% | 0.77 | -0.070 | -17.1% | -21.1% | -0.44 | 3.5% | -6.5% | 112.8% |
| 15m-break-3R-1130 | 336 | 50.9% | 0.86 | -0.036 | -6.6% | -8.1% | -0.38 | 1.0% | -1.1% | 112.8% |
| 15m-close-2R-1555 | 663 | 43.9% | 1.08 | 0.034 | 11.5% | -14.3% | 0.34 | 4.8% | -5.5% | 112.8% |
| 15m-close-2R-1130 | 663 | 47.4% | 1.00 | -0.010 | 0.4% | -17.0% | 0.03 | 1.8% | -1.4% | 112.8% |
| 15m-close-3R-1555 | 663 | 42.5% | 1.03 | 0.018 | 4.8% | -15.2% | 0.16 | 5.4% | -7.0% | 112.8% |
| 15m-close-3R-1130 | 663 | 46.5% | 0.97 | -0.027 | -3.0% | -17.8% | -0.08 | 1.9% | -1.4% | 112.8% |

#### Grid, test, long

| Config | Trades | Win | PF | Exp (R) | Total | Max DD | Sharpe | Exposure | SPY matched | SPY B&H |
|---|---|---|---|---|---|---|---|---|---|---|
| 5m-break-2R-1555 **(primary)** | 323 | 43.3% | 0.95 | 0.007 | -4.0% | -15.5% | -0.19 | 4.8% | 2.3% | 96.5% |
| 5m-break-2R-1130 | 323 | 44.9% | 0.92 | 0.002 | -5.0% | -16.4% | -0.27 | 1.7% | 0.3% | 96.5% |
| 5m-break-3R-1555 | 323 | 42.7% | 0.94 | 0.007 | -4.5% | -15.8% | -0.21 | 5.2% | 2.8% | 96.5% |
| 5m-break-3R-1130 | 323 | 44.3% | 0.90 | -0.002 | -6.2% | -17.1% | -0.35 | 1.8% | 0.6% | 96.5% |
| 5m-close-2R-1555 | 523 | 45.3% | 1.21 | 0.126 | 26.1% | -8.2% | 0.99 | 5.2% | 2.8% | 96.5% |
| 5m-close-2R-1130 | 523 | 44.2% | 1.08 | 0.068 | 8.7% | -11.0% | 0.41 | 2.1% | 0.6% | 96.5% |
| 5m-close-3R-1555 | 523 | 42.6% | 1.21 | 0.142 | 26.7% | -9.1% | 0.95 | 6.2% | 4.0% | 96.5% |
| 5m-close-3R-1130 | 523 | 42.1% | 1.09 | 0.082 | 9.5% | -10.4% | 0.42 | 2.3% | 0.6% | 96.5% |
| 15m-break-2R-1555 | 181 | 48.1% | 1.02 | 0.018 | 0.6% | -11.2% | 0.06 | 3.3% | 3.2% | 96.5% |
| 15m-break-2R-1130 | 181 | 47.5% | 0.96 | 0.003 | -1.1% | -8.1% | -0.09 | 1.0% | 1.0% | 96.5% |
| 15m-break-3R-1555 | 181 | 47.5% | 1.05 | 0.035 | 1.7% | -11.0% | 0.14 | 3.4% | 3.8% | 96.5% |
| 15m-break-3R-1130 | 181 | 47.0% | 0.93 | -0.002 | -2.0% | -7.9% | -0.18 | 1.0% | 1.1% | 96.5% |
| 15m-close-2R-1555 | 439 | 41.7% | 0.92 | -0.034 | -8.0% | -16.3% | -0.37 | 5.7% | 6.0% | 96.5% |
| 15m-close-2R-1130 | 439 | 39.9% | 0.82 | -0.070 | -14.0% | -19.4% | -0.84 | 2.1% | 1.9% | 96.5% |
| 15m-close-3R-1555 | 439 | 41.0% | 0.96 | -0.014 | -3.9% | -15.6% | -0.15 | 6.2% | 7.5% | 96.5% |
| 15m-close-3R-1130 | 439 | 39.6% | 0.86 | -0.046 | -10.6% | -17.4% | -0.59 | 2.2% | 2.2% | 96.5% |

#### Grid, test, short

| Config | Trades | Win | PF | Exp (R) | Total | Max DD | Sharpe | Exposure | SPY matched | SPY B&H |
|---|---|---|---|---|---|---|---|---|---|---|
| 5m-break-2R-1555 **(primary)** | 366 | 50.0% | 1.17 | 0.045 | 12.3% | -7.3% | 0.65 | 5.6% | -2.7% | 96.5% |
| 5m-break-2R-1130 | 366 | 47.3% | 1.08 | 0.007 | 4.9% | -8.6% | 0.30 | 1.9% | -1.1% | 96.5% |
| 5m-break-3R-1555 | 366 | 49.5% | 1.24 | 0.068 | 17.7% | -7.2% | 0.82 | 6.0% | -3.4% | 96.5% |
| 5m-break-3R-1130 | 366 | 47.0% | 1.09 | 0.006 | 5.6% | -8.9% | 0.32 | 2.0% | -1.2% | 96.5% |
| 5m-close-2R-1555 | 597 | 39.9% | 0.99 | -0.039 | -1.2% | -7.7% | -0.02 | 5.8% | -0.9% | 96.5% |
| 5m-close-2R-1130 | 597 | 38.9% | 0.92 | -0.071 | -8.6% | -11.3% | -0.39 | 2.3% | -0.3% | 96.5% |
| 5m-close-3R-1555 | 597 | 38.2% | 1.02 | -0.014 | 3.0% | -9.8% | 0.15 | 6.8% | -1.7% | 96.5% |
| 5m-close-3R-1130 | 597 | 38.0% | 0.93 | -0.053 | -7.3% | -13.1% | -0.30 | 2.6% | -0.4% | 96.5% |
| 15m-break-2R-1555 | 213 | 49.8% | 0.95 | -0.029 | -2.1% | -10.6% | -0.16 | 4.0% | -1.2% | 96.5% |
| 15m-break-2R-1130 | 213 | 44.6% | 0.80 | -0.068 | -6.3% | -11.1% | -0.63 | 1.2% | -0.3% | 96.5% |
| 15m-break-3R-1555 | 213 | 49.8% | 0.98 | -0.016 | -0.9% | -10.4% | -0.05 | 4.0% | -1.7% | 96.5% |
| 15m-break-3R-1130 | 213 | 44.6% | 0.80 | -0.070 | -6.4% | -11.0% | -0.64 | 1.2% | -0.4% | 96.5% |
| 15m-close-2R-1555 | 495 | 46.3% | 1.04 | -0.024 | 3.5% | -8.5% | 0.19 | 6.9% | -3.8% | 96.5% |
| 15m-close-2R-1130 | 495 | 43.8% | 0.90 | -0.071 | -7.7% | -11.6% | -0.42 | 2.5% | -1.1% | 96.5% |
| 15m-close-3R-1555 | 495 | 45.7% | 1.04 | -0.015 | 3.9% | -9.1% | 0.20 | 7.4% | -4.9% | 96.5% |
| 15m-close-3R-1130 | 495 | 43.2% | 0.87 | -0.072 | -9.6% | -11.8% | -0.55 | 2.5% | -1.1% | 96.5% |

#### Filters on primary, build

| Variant | Trades | Win | PF | Exp (R) | Total | Max DD | Sharpe | Exposure | SPY matched | SPY B&H |
|---|---|---|---|---|---|---|---|---|---|---|
| vwap long | 420 | 43.6% | 0.99 | 0.019 | -0.9% | -17.0% | -0.01 | 3.1% | 10.6% | 112.8% |
| vwap short | 529 | 48.2% | 1.26 | 0.129 | 30.7% | -6.1% | 0.83 | 4.2% | -5.9% | 112.8% |
| market long | 399 | 42.6% | 0.96 | 0.002 | -3.6% | -20.3% | -0.11 | 2.8% | 7.1% | 112.8% |
| market short | 329 | 48.3% | 1.07 | 0.090 | 5.8% | -14.2% | 0.17 | 2.6% | -2.2% | 112.8% |
| rank_rel_gap long | 447 | 43.6% | 1.00 | 0.025 | 0.4% | -16.0% | 0.04 | 3.2% | 9.3% | 112.8% |
| rank_rel_gap short | 562 | 48.2% | 1.12 | 0.100 | 17.1% | -15.6% | 0.36 | 4.4% | -5.6% | 112.8% |
| current_universe long | 460 | 42.8% | 0.96 | 0.012 | -4.2% | -10.6% | -0.11 | 3.1% | 10.5% | 112.8% |
| current_universe short | 575 | 45.0% | 0.97 | 0.002 | -3.5% | -15.7% | -0.04 | 4.4% | -3.8% | 112.8% |

#### Costs on primary, build

| Slippage/side | Trades | Win | PF | Exp (R) | Total | Max DD | Sharpe | Exposure | SPY matched | SPY B&H |
|---|---|---|---|---|---|---|---|---|---|---|
| 0.00% long | 459 | 44.9% | 1.06 | 0.068 | 7.0% | -16.4% | 0.24 | 3.2% | 8.8% | 112.8% |
| 0.00% short | 580 | 49.5% | 1.24 | 0.158 | 34.2% | -15.5% | 0.65 | 4.5% | -4.2% | 112.8% |
| 0.05% long | 455 | 43.1% | 0.97 | 0.012 | -3.8% | -19.2% | -0.10 | 3.2% | 9.6% | 112.8% |
| 0.05% short | 572 | 47.4% | 1.08 | 0.079 | 11.6% | -16.4% | 0.26 | 4.5% | -5.3% | 112.8% |
| 0.10% long | 450 | 42.2% | 0.87 | -0.045 | -14.4% | -26.7% | -0.49 | 3.2% | 9.8% | 112.8% |
| 0.10% short | 568 | 46.3% | 0.99 | 0.019 | -1.1% | -16.9% | 0.01 | 4.5% | -5.1% | 112.8% |

#### Filters on primary, test

| Variant | Trades | Win | PF | Exp (R) | Total | Max DD | Sharpe | Exposure | SPY matched | SPY B&H |
|---|---|---|---|---|---|---|---|---|---|---|
| vwap long | 296 | 43.6% | 0.96 | 0.007 | -2.7% | -14.8% | -0.12 | 4.4% | 2.4% | 96.5% |
| vwap short | 331 | 51.1% | 1.25 | 0.075 | 16.3% | -5.0% | 0.87 | 5.2% | -3.2% | 96.5% |
| market long | 283 | 42.8% | 0.92 | -0.012 | -5.4% | -15.6% | -0.29 | 4.1% | 2.9% | 96.5% |
| market short | 202 | 51.5% | 1.08 | 0.013 | 3.3% | -6.8% | 0.27 | 3.1% | -0.7% | 96.5% |
| rank_rel_gap long | 320 | 42.8% | 0.91 | -0.007 | -6.4% | -14.7% | -0.33 | 4.7% | 2.2% | 96.5% |
| rank_rel_gap short | 371 | 49.3% | 1.17 | 0.042 | 12.9% | -5.2% | 0.65 | 5.6% | -2.7% | 96.5% |
| current_universe long | 366 | 41.8% | 0.92 | -0.004 | -7.0% | -15.4% | -0.34 | 5.2% | 3.1% | 96.5% |
| current_universe short | 423 | 47.8% | 1.06 | 0.012 | 5.3% | -6.2% | 0.27 | 6.1% | -3.5% | 96.5% |

#### Costs on primary, test

| Slippage/side | Trades | Win | PF | Exp (R) | Total | Max DD | Sharpe | Exposure | SPY matched | SPY B&H |
|---|---|---|---|---|---|---|---|---|---|---|
| 0.00% long | 326 | 44.5% | 1.06 | 0.064 | 4.5% | -10.7% | 0.26 | 4.7% | 2.2% | 96.5% |
| 0.00% short | 374 | 50.5% | 1.28 | 0.093 | 20.5% | -6.6% | 1.01 | 5.7% | -1.8% | 96.5% |
| 0.05% long | 323 | 43.3% | 0.95 | 0.007 | -4.0% | -15.5% | -0.19 | 4.8% | 2.3% | 96.5% |
| 0.05% short | 366 | 50.0% | 1.17 | 0.045 | 12.3% | -7.3% | 0.65 | 5.6% | -2.7% | 96.5% |
| 0.10% long | 319 | 42.6% | 0.86 | -0.036 | -9.9% | -20.1% | -0.53 | 4.8% | 3.2% | 96.5% |
| 0.10% short | 356 | 46.9% | 0.99 | -0.027 | -0.7% | -10.8% | -0.02 | 5.5% | -2.5% | 96.5% |

#### Earnings-day trades (primary)

| Period | Dir | Earnings trades | Win | Exp (R) | Other trades | Win | Exp (R) |
|---|---|---|---|---|---|---|---|
| build | long | 221 | 47.5% | 0.099 | 234 | 38.9% | -0.071 |
| build | short | 264 | 49.2% | 0.160 | 308 | 45.8% | 0.009 |
| test | long | 119 | 49.6% | 0.148 | 204 | 39.7% | -0.075 |
| test | short | 124 | 55.6% | 0.160 | 242 | 47.1% | -0.014 |
