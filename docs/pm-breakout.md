# Premarket high/low breakout (2026-11-28)

Spec: `docs/specs/pm-breakout-spec.md` part A (Gate 1: A, "use best
judgement"). Code: `backend/app/quant/intraday/pm_breakout.py`; run:
`python scripts/open_candle.py backtest-pmb`; tests:
`tests/test_pm_breakout.py`. Raw numbers: `data/reports/pm_breakout.json`.

## Verdict

**No edge. Paper only.** The pre-registered primary (stop at the opening
range so far, 2R, exit 15:55) failed. Longs made +0.104R in build but lost
-0.137R in test. Shorts were +0.122R and +0.076R, but on only 44 and 24
trades. None of the four results is statistically significant (|t| ≤ 1.0).

Half of the shortlist broke its premarket level inside the first 5-minute
bar (1,633 of 3,333). Those have no opening range yet, so the primary skips
them. That is why it trades so little.

The variant with the stop at the opposite premarket level trades more, and
it was positive in all four cells:

| Period | Side | Trades | Exp (R) | t |
|---|---|---|---|---|
| Build | Long | 203 | 0.025 | 0.3 |
| Build | Short | 137 | 0.117 | 1.3 |
| Test | Long | 110 | 0.114 | 1.2 |
| Test | Short | 57 | 0.198 | 1.4 |

It is 1 of 8 variants, none of its results is significant, and its returns are small (+7% in
test against SPY's +96.5%). It is worth carrying into forward paper trading, not
into money.

Earnings days again carry the long side. Primary long trades on earnings days
made +0.29R in build and +0.31R in test, while non-earnings trades made
-0.15R and -0.37R. That matches the open-candle test, on the same
large-cap data.

## Rules as tested

Same shortlist, portfolio and costs as docs/open-candle.md. PM high/low are
the high/low of the 04:00-09:25 5-minute bars. Long: open below PM high, and
a bar starting 09:30-09:40 trades above it. Short: the mirror on PM low. The
first break wins, and a bar breaking both is skipped. Fill at the level, or
at the open if the bar gaps through. The stop is the low or high of the
completed bars before the entry bar (primary), or the opposite PM level.
Risk must be 0.2-3% of the price.

Status counts (primary): 1,633 first-bar breaks, 1,293 no break by 09:45,
231 traded, 128 risk over 3%, 42 bars broke both levels and 6
open-mismatch skips.

Bug found and fixed before these numbers: the first run used the entry bar's
own low as the stop, so most trades "stopped" on their fill bar (-0.9R
average). The stop now uses only completed bars (test
`test_range_stop_uses_bars_before_the_entry_bar`).

## Full tables (script output)

#### Grid, build, long

| Config | Trades | Win | PF | Exp (R) | Total | Max DD | Sharpe | Exposure | SPY matched | SPY B&H |
|---|---|---|---|---|---|---|---|---|---|---|
| range-2R-1555 **(primary)** | 101 | 51.5% | 1.18 | 0.104 | 3.6% | -5.7% | 0.29 | 0.7% | 3.0% | 112.8% |
| range-2R-1130 | 101 | 43.6% | 1.02 | 0.024 | 0.3% | -6.1% | 0.04 | 0.3% | 0.8% | 112.8% |
| range-3R-1555 | 101 | 48.5% | 1.15 | 0.065 | 2.9% | -5.3% | 0.23 | 0.8% | 3.5% | 112.8% |
| range-3R-1130 | 101 | 42.6% | 0.96 | -0.026 | -0.7% | -6.3% | -0.05 | 0.3% | 0.9% | 112.8% |
| pm_level-2R-1555 | 203 | 45.3% | 0.98 | 0.025 | -0.9% | -9.7% | -0.03 | 1.8% | 6.3% | 112.8% |
| pm_level-2R-1130 | 203 | 46.8% | 1.02 | 0.038 | 0.7% | -7.5% | 0.05 | 0.7% | 1.7% | 112.8% |
| pm_level-3R-1555 | 203 | 44.3% | 1.02 | 0.034 | 1.0% | -9.6% | 0.06 | 1.9% | 6.7% | 112.8% |
| pm_level-3R-1130 | 203 | 46.8% | 1.06 | 0.057 | 2.6% | -7.1% | 0.15 | 0.7% | 1.7% | 112.8% |

#### Grid, build, short

| Config | Trades | Win | PF | Exp (R) | Total | Max DD | Sharpe | Exposure | SPY matched | SPY B&H |
|---|---|---|---|---|---|---|---|---|---|---|
| range-2R-1555 **(primary)** | 44 | 56.8% | 1.22 | 0.122 | 1.6% | -3.0% | 0.22 | 0.4% | 1.1% | 112.8% |
| range-2R-1130 | 44 | 54.5% | 1.22 | 0.066 | 1.3% | -2.5% | 0.19 | 0.2% | 0.2% | 112.8% |
| range-3R-1555 | 44 | 54.5% | 1.17 | 0.133 | 1.3% | -3.3% | 0.17 | 0.5% | 1.2% | 112.8% |
| range-3R-1130 | 44 | 54.5% | 1.25 | 0.091 | 1.5% | -2.6% | 0.22 | 0.2% | 0.2% | 112.8% |
| pm_level-2R-1555 | 137 | 53.3% | 1.21 | 0.117 | 6.2% | -3.7% | 0.40 | 1.2% | -0.3% | 112.8% |
| pm_level-2R-1130 | 137 | 51.1% | 1.07 | 0.038 | 1.8% | -2.9% | 0.14 | 0.4% | -0.2% | 112.8% |
| pm_level-3R-1555 | 137 | 53.3% | 1.18 | 0.092 | 5.1% | -3.3% | 0.33 | 1.4% | -1.0% | 112.8% |
| pm_level-3R-1130 | 137 | 51.1% | 1.03 | 0.011 | 0.7% | -3.1% | 0.06 | 0.5% | -0.2% | 112.8% |

#### Grid, test, long

| Config | Trades | Win | PF | Exp (R) | Total | Max DD | Sharpe | Exposure | SPY matched | SPY B&H |
|---|---|---|---|---|---|---|---|---|---|---|
| range-2R-1555 **(primary)** | 62 | 35.5% | 0.74 | -0.137 | -4.0% | -8.2% | -0.51 | 0.9% | -0.2% | 96.5% |
| range-2R-1130 | 62 | 40.3% | 0.79 | -0.090 | -2.7% | -5.6% | -0.40 | 0.3% | 0.1% | 96.5% |
| range-3R-1555 | 62 | 33.9% | 0.67 | -0.210 | -5.2% | -8.6% | -0.69 | 1.0% | 0.0% | 96.5% |
| range-3R-1130 | 62 | 38.7% | 0.71 | -0.146 | -3.7% | -5.7% | -0.59 | 0.3% | 0.1% | 96.5% |
| pm_level-2R-1555 | 110 | 50.9% | 1.29 | 0.114 | 7.4% | -4.1% | 0.57 | 1.8% | 1.4% | 96.5% |
| pm_level-2R-1130 | 110 | 50.0% | 1.32 | 0.101 | 7.0% | -4.0% | 0.58 | 0.6% | 0.2% | 96.5% |
| pm_level-3R-1555 | 110 | 50.9% | 1.31 | 0.114 | 7.8% | -4.0% | 0.58 | 2.0% | 1.3% | 96.5% |
| pm_level-3R-1130 | 110 | 50.0% | 1.37 | 0.118 | 8.2% | -4.0% | 0.65 | 0.7% | 0.3% | 96.5% |

#### Grid, test, short

| Config | Trades | Win | PF | Exp (R) | Total | Max DD | Sharpe | Exposure | SPY matched | SPY B&H |
|---|---|---|---|---|---|---|---|---|---|---|
| range-2R-1555 **(primary)** | 24 | 50.0% | 1.47 | 0.076 | 2.2% | -1.6% | 0.40 | 0.4% | -0.2% | 96.5% |
| range-2R-1130 | 24 | 45.8% | 1.23 | 0.056 | 0.9% | -1.9% | 0.19 | 0.2% | -0.1% | 96.5% |
| range-3R-1555 | 24 | 50.0% | 1.50 | 0.105 | 2.3% | -1.4% | 0.42 | 0.5% | -0.2% | 96.5% |
| range-3R-1130 | 24 | 45.8% | 1.15 | 0.037 | 0.6% | -1.9% | 0.14 | 0.2% | -0.1% | 96.5% |
| pm_level-2R-1555 | 57 | 54.4% | 1.63 | 0.198 | 6.9% | -2.9% | 0.76 | 1.0% | 0.0% | 96.5% |
| pm_level-2R-1130 | 57 | 57.9% | 1.66 | 0.168 | 6.1% | -2.6% | 0.76 | 0.4% | -0.0% | 96.5% |
| pm_level-3R-1555 | 57 | 54.4% | 1.61 | 0.198 | 6.8% | -2.9% | 0.73 | 1.1% | -0.5% | 96.5% |
| pm_level-3R-1130 | 57 | 57.9% | 1.57 | 0.144 | 5.3% | -2.6% | 0.69 | 0.4% | -0.1% | 96.5% |

#### Filters on primary, build

| Variant | Trades | Win | PF | Exp (R) | Total | Max DD | Sharpe | Exposure | SPY matched | SPY B&H |
|---|---|---|---|---|---|---|---|---|---|---|
| current_universe long | 102 | 48.0% | 1.05 | 0.074 | 1.1% | -5.5% | 0.09 | 0.7% | 2.6% | 112.8% |
| current_universe short | 43 | 53.5% | 1.34 | 0.079 | 2.6% | -1.5% | 0.29 | 0.4% | 0.2% | 112.8% |

#### Costs on primary, build

| Slippage/side | Trades | Win | PF | Exp (R) | Total | Max DD | Sharpe | Exposure | SPY matched | SPY B&H |
|---|---|---|---|---|---|---|---|---|---|---|
| 0.00% long | 102 | 52.0% | 1.29 | 0.156 | 5.5% | -5.1% | 0.43 | 0.7% | 2.9% | 112.8% |
| 0.00% short | 47 | 59.6% | 1.84 | 0.263 | 5.9% | -2.3% | 0.62 | 0.5% | 0.9% | 112.8% |
| 0.05% long | 101 | 51.5% | 1.18 | 0.104 | 3.6% | -5.7% | 0.29 | 0.7% | 3.0% | 112.8% |
| 0.05% short | 44 | 56.8% | 1.22 | 0.122 | 1.6% | -3.0% | 0.22 | 0.4% | 1.1% | 112.8% |
| 0.10% long | 98 | 48.0% | 0.99 | 0.012 | -0.2% | -6.2% | -0.01 | 0.7% | 2.8% | 112.8% |
| 0.10% short | 44 | 50.0% | 1.09 | 0.069 | 0.7% | -3.3% | 0.10 | 0.4% | 1.1% | 112.8% |

#### Filters on primary, test

| Variant | Trades | Win | PF | Exp (R) | Total | Max DD | Sharpe | Exposure | SPY matched | SPY B&H |
|---|---|---|---|---|---|---|---|---|---|---|
| current_universe long | 75 | 42.7% | 1.06 | 0.035 | 1.1% | -6.2% | 0.13 | 1.1% | 0.1% | 96.5% |
| current_universe short | 25 | 56.0% | 1.92 | 0.260 | 4.2% | -1.6% | 0.68 | 0.4% | -1.2% | 96.5% |

#### Costs on primary, test

| Slippage/side | Trades | Win | PF | Exp (R) | Total | Max DD | Sharpe | Exposure | SPY matched | SPY B&H |
|---|---|---|---|---|---|---|---|---|---|---|
| 0.00% long | 64 | 35.9% | 0.77 | -0.111 | -3.6% | -8.2% | -0.45 | 0.9% | -0.0% | 96.5% |
| 0.00% short | 24 | 54.2% | 1.71 | 0.245 | 3.0% | -1.4% | 0.55 | 0.4% | -0.2% | 96.5% |
| 0.05% long | 62 | 35.5% | 0.74 | -0.137 | -4.0% | -8.2% | -0.51 | 0.9% | -0.2% | 96.5% |
| 0.05% short | 24 | 50.0% | 1.47 | 0.076 | 2.2% | -1.6% | 0.40 | 0.4% | -0.2% | 96.5% |
| 0.10% long | 61 | 34.4% | 0.65 | -0.192 | -5.8% | -8.9% | -0.74 | 0.8% | -0.1% | 96.5% |
| 0.10% short | 23 | 52.2% | 1.60 | 0.081 | 2.6% | -1.8% | 0.48 | 0.4% | -0.4% | 96.5% |

#### Earnings-day trades (primary)

| Period | Dir | Earnings trades | Win | Exp (R) | Other trades | Win | Exp (R) |
|---|---|---|---|---|---|---|---|
| build | long | 58 | 58.6% | 0.292 | 43 | 41.9% | -0.150 |
| build | short | 25 | 56.0% | 0.068 | 19 | 57.9% | 0.193 |
| test | long | 21 | 52.4% | 0.309 | 41 | 26.8% | -0.366 |
| test | short | 8 | 62.5% | 0.408 | 16 | 43.8% | -0.090 |
