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
  sessions, about 2 a day; the cap of 5 bound on 147 sessions.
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
  time-weighted exposure that day, so like the strategy it never holds overnight.
- Primary status counts: 1,729 traded, 987 risk outside 0.2-3%, 430 no
  break before 11:00, 181 doji, 6 skipped for an open mismatch over 3%
  between the daily and 5-min data.

## Reading the grid

32 rows per period (16 configs x 2 directions). Only the primary was
pre-registered to pass or fail. Others that look good, such as the 5-min
close entry long in test (+26%, 0.125R), lost money in build (-7.5%), so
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
| 5m-close-2R-1555 | 659 | 38.5% | 0.95 | -0.030 | -7.5% | -22.6% | -0.20 | 2.8% | 6.9% | 112.8% |
| 5m-close-2R-1130 | 659 | 39.5% | 0.91 | -0.046 | -12.7% | -24.2% | -0.40 | 1.2% | 2.8% | 112.8% |
| 5m-close-3R-1555 | 659 | 35.7% | 0.94 | -0.028 | -9.7% | -23.7% | -0.25 | 3.5% | 10.5% | 112.8% |
| 5m-close-3R-1130 | 659 | 37.0% | 0.89 | -0.054 | -15.4% | -24.9% | -0.47 | 1.4% | 3.3% | 112.8% |
| 15m-break-2R-1555 | 306 | 46.7% | 1.07 | 0.023 | 4.2% | -9.0% | 0.19 | 3.1% | 8.9% | 112.8% |
| 15m-break-2R-1130 | 306 | 45.4% | 0.86 | -0.028 | -6.3% | -11.1% | -0.34 | 1.0% | 2.5% | 112.8% |
| 15m-break-3R-1555 | 306 | 46.4% | 1.04 | 0.015 | 2.5% | -9.5% | 0.12 | 3.2% | 10.9% | 112.8% |
| 15m-break-3R-1130 | 306 | 45.4% | 0.86 | -0.027 | -6.7% | -11.2% | -0.36 | 1.0% | 2.6% | 112.8% |
| 15m-close-2R-1555 | 590 | 42.0% | 0.92 | -0.060 | -9.6% | -16.3% | -0.30 | 4.1% | 11.2% | 112.8% |
| 15m-close-2R-1130 | 590 | 43.2% | 0.86 | -0.069 | -13.2% | -16.8% | -0.50 | 1.5% | 3.1% | 112.8% |
| 15m-close-3R-1555 | 590 | 40.8% | 0.92 | -0.047 | -10.1% | -16.0% | -0.30 | 4.6% | 13.2% | 112.8% |
| 15m-close-3R-1130 | 590 | 43.1% | 0.85 | -0.068 | -14.4% | -17.9% | -0.54 | 1.6% | 3.5% | 112.8% |

#### Grid, build, short

| Config | Trades | Win | PF | Exp (R) | Total | Max DD | Sharpe | Exposure | SPY matched | SPY B&H |
|---|---|---|---|---|---|---|---|---|---|---|
| 5m-break-2R-1555 **(primary)** | 572 | 47.4% | 1.08 | 0.079 | 11.6% | -16.4% | 0.26 | 4.5% | -5.3% | 112.8% |
| 5m-break-2R-1130 | 572 | 49.5% | 1.12 | 0.054 | 12.4% | -6.4% | 0.43 | 1.6% | -1.3% | 112.8% |
| 5m-break-3R-1555 | 572 | 46.5% | 1.12 | 0.095 | 18.2% | -16.0% | 0.37 | 5.0% | -7.8% | 112.8% |
| 5m-break-3R-1130 | 572 | 49.0% | 1.14 | 0.056 | 13.8% | -8.1% | 0.44 | 1.7% | -1.4% | 112.8% |
| 5m-close-2R-1555 | 782 | 41.9% | 1.08 | 0.063 | 12.8% | -11.5% | 0.35 | 3.8% | 1.4% | 112.8% |
| 5m-close-2R-1130 | 782 | 44.8% | 1.07 | 0.048 | 9.5% | -8.9% | 0.30 | 1.6% | 1.0% | 112.8% |
| 5m-close-3R-1555 | 782 | 39.3% | 1.09 | 0.079 | 16.6% | -11.1% | 0.40 | 4.8% | -0.2% | 112.8% |
| 5m-close-3R-1130 | 782 | 42.7% | 1.06 | 0.045 | 8.6% | -8.9% | 0.26 | 1.9% | 0.8% | 112.8% |
| 15m-break-2R-1555 | 337 | 45.1% | 0.77 | -0.064 | -16.5% | -19.0% | -0.43 | 3.4% | -6.0% | 112.8% |
| 15m-break-2R-1130 | 337 | 51.0% | 0.88 | -0.028 | -5.4% | -7.2% | -0.31 | 1.0% | -1.1% | 112.8% |
| 15m-break-3R-1555 | 337 | 44.5% | 0.76 | -0.071 | -17.5% | -21.1% | -0.45 | 3.5% | -6.3% | 112.8% |
| 15m-break-3R-1130 | 337 | 51.0% | 0.86 | -0.034 | -6.2% | -8.1% | -0.35 | 1.0% | -1.1% | 112.8% |
| 15m-close-2R-1555 | 666 | 44.0% | 1.09 | 0.039 | 12.6% | -14.4% | 0.36 | 4.8% | -5.6% | 112.8% |
| 15m-close-2R-1130 | 666 | 47.6% | 1.01 | -0.005 | 1.6% | -16.9% | 0.08 | 1.8% | -1.5% | 112.8% |
| 15m-close-3R-1555 | 666 | 42.6% | 1.04 | 0.024 | 6.1% | -13.9% | 0.19 | 5.4% | -7.1% | 112.8% |
| 15m-close-3R-1130 | 666 | 46.7% | 0.98 | -0.020 | -1.9% | -17.8% | -0.04 | 1.9% | -1.4% | 112.8% |

#### Grid, test, long

| Config | Trades | Win | PF | Exp (R) | Total | Max DD | Sharpe | Exposure | SPY matched | SPY B&H |
|---|---|---|---|---|---|---|---|---|---|---|
| 5m-break-2R-1555 **(primary)** | 323 | 43.3% | 0.95 | 0.007 | -4.0% | -15.5% | -0.19 | 4.8% | 2.3% | 96.5% |
| 5m-break-2R-1130 | 323 | 44.9% | 0.92 | 0.002 | -5.0% | -16.4% | -0.27 | 1.7% | 0.3% | 96.5% |
| 5m-break-3R-1555 | 323 | 42.7% | 0.94 | 0.007 | -4.5% | -15.8% | -0.21 | 5.2% | 2.8% | 96.5% |
| 5m-break-3R-1130 | 323 | 44.3% | 0.90 | -0.002 | -6.2% | -17.1% | -0.35 | 1.8% | 0.6% | 96.5% |
| 5m-close-2R-1555 | 528 | 45.3% | 1.21 | 0.125 | 26.1% | -8.2% | 0.99 | 5.2% | 2.8% | 96.5% |
| 5m-close-2R-1130 | 528 | 44.1% | 1.08 | 0.066 | 8.4% | -10.9% | 0.40 | 2.1% | 0.5% | 96.5% |
| 5m-close-3R-1555 | 528 | 42.6% | 1.20 | 0.140 | 26.8% | -8.9% | 0.95 | 6.2% | 3.8% | 96.5% |
| 5m-close-3R-1130 | 528 | 42.0% | 1.08 | 0.080 | 9.0% | -10.9% | 0.40 | 2.3% | 0.6% | 96.5% |
| 15m-break-2R-1555 | 181 | 48.1% | 1.02 | 0.018 | 0.6% | -11.2% | 0.06 | 3.3% | 3.2% | 96.5% |
| 15m-break-2R-1130 | 181 | 47.5% | 0.96 | 0.003 | -1.1% | -8.1% | -0.09 | 1.0% | 1.0% | 96.5% |
| 15m-break-3R-1555 | 181 | 47.5% | 1.05 | 0.035 | 1.7% | -11.0% | 0.14 | 3.4% | 3.8% | 96.5% |
| 15m-break-3R-1130 | 181 | 47.0% | 0.93 | -0.002 | -2.0% | -7.9% | -0.18 | 1.0% | 1.1% | 96.5% |
| 15m-close-2R-1555 | 444 | 42.3% | 0.94 | -0.026 | -6.1% | -15.9% | -0.27 | 5.8% | 6.0% | 96.5% |
| 15m-close-2R-1130 | 444 | 39.9% | 0.82 | -0.066 | -13.7% | -20.0% | -0.81 | 2.1% | 1.9% | 96.5% |
| 15m-close-3R-1555 | 444 | 41.7% | 0.98 | -0.006 | -1.6% | -15.5% | -0.04 | 6.4% | 7.5% | 96.5% |
| 15m-close-3R-1130 | 444 | 39.6% | 0.87 | -0.043 | -10.2% | -17.7% | -0.56 | 2.2% | 2.2% | 96.5% |

#### Grid, test, short

| Config | Trades | Win | PF | Exp (R) | Total | Max DD | Sharpe | Exposure | SPY matched | SPY B&H |
|---|---|---|---|---|---|---|---|---|---|---|
| 5m-break-2R-1555 **(primary)** | 366 | 50.0% | 1.17 | 0.045 | 12.3% | -7.3% | 0.65 | 5.6% | -2.7% | 96.5% |
| 5m-break-2R-1130 | 366 | 47.3% | 1.08 | 0.007 | 4.9% | -8.6% | 0.30 | 1.9% | -1.1% | 96.5% |
| 5m-break-3R-1555 | 366 | 49.5% | 1.24 | 0.068 | 17.7% | -7.2% | 0.82 | 6.0% | -3.4% | 96.5% |
| 5m-break-3R-1130 | 366 | 47.0% | 1.09 | 0.006 | 5.6% | -8.9% | 0.32 | 2.0% | -1.2% | 96.5% |
| 5m-close-2R-1555 | 600 | 39.8% | 0.98 | -0.041 | -2.9% | -7.8% | -0.10 | 5.8% | -0.9% | 96.5% |
| 5m-close-2R-1130 | 600 | 38.8% | 0.91 | -0.072 | -9.1% | -11.3% | -0.42 | 2.3% | -0.2% | 96.5% |
| 5m-close-3R-1555 | 600 | 38.2% | 1.02 | -0.017 | 2.2% | -9.9% | 0.12 | 6.8% | -1.7% | 96.5% |
| 5m-close-3R-1130 | 600 | 38.0% | 0.93 | -0.054 | -7.7% | -13.4% | -0.33 | 2.6% | -0.4% | 96.5% |
| 15m-break-2R-1555 | 213 | 49.8% | 0.95 | -0.029 | -2.1% | -10.6% | -0.16 | 4.0% | -1.2% | 96.5% |
| 15m-break-2R-1130 | 213 | 44.6% | 0.80 | -0.068 | -6.3% | -11.1% | -0.63 | 1.2% | -0.3% | 96.5% |
| 15m-break-3R-1555 | 213 | 49.8% | 0.98 | -0.016 | -0.9% | -10.4% | -0.05 | 4.0% | -1.7% | 96.5% |
| 15m-break-3R-1130 | 213 | 44.6% | 0.80 | -0.070 | -6.4% | -11.0% | -0.64 | 1.2% | -0.4% | 96.5% |
| 15m-close-2R-1555 | 501 | 46.1% | 1.02 | -0.026 | 2.3% | -8.9% | 0.14 | 7.0% | -3.4% | 96.5% |
| 15m-close-2R-1130 | 501 | 43.7% | 0.90 | -0.070 | -8.0% | -11.9% | -0.44 | 2.5% | -1.0% | 96.5% |
| 15m-close-3R-1555 | 501 | 45.5% | 1.03 | -0.017 | 2.9% | -9.5% | 0.16 | 7.6% | -4.5% | 96.5% |
| 15m-close-3R-1130 | 501 | 43.1% | 0.87 | -0.072 | -10.0% | -12.1% | -0.57 | 2.6% | -1.0% | 96.5% |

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
