# Earnings-day gap-ups in small/mid caps (2026-11-28)

Pre-registered in `docs/specs/pm-breakout-spec.md` (part B1) before any
small/mid-cap result was seen. Run: `python scripts/earnings_gap_smallcap.py
backtest`; raw numbers: `data/reports/earnings_gap_smallcap.json`.

## Verdict

**Inconclusive: too few trades.** The primary rules (5-min open candle, break
entry, 2R, exit 15:55) traded only 113 times in eleven years. Expectancy was
positive in all four cells: long +0.26R build / +0.04R test, short
+0.14R / +0.10R. But the test period had 19 longs and 11 shorts, far below
the 100 the pass bar needs. It neither confirms nor kills the earnings lead.

Why so few: 5,776 earnings gap-up days passed the daily pre-screen, and 1,450
made the premarket shortlist. Of those, 1,267 (87%) had a first 5-minute
candle wider than 3% of the price, so the risk rule skipped them. Small caps
move too much in the first 5 minutes for a 3% risk cap.

Costs are not the problem here. Build stayed positive at 0.20% slippage per
side, though that is on 72 trades.

## Data

Universe: 1,219 EDGAR-classified common stocks in `data/raw_broad` (active
and delisted, so no survivorship bias), excluding every large-cap name we
used before. Premarket 5-minute bars were fetched for each event day and its
20 prior sessions (923k bars). Regular 5-minute bars were fetched for the
1,450 shortlisted days. All bars are Alpaca SIP, all-adjusted. The $5 test
uses traded prices.

## What would test it properly (needs A's OK, new pre-registration)

A wider risk cap (say 6%), or the 15-minute candle with entry at its close,
would admit most of the 1,267 skipped days. Either would be a new rule, so it
needs to be fixed before we run it.

## Full tables (script output)

#### Grid, build, long

| Config | Trades | Win | PF | Exp (R) | Total | Max DD | Sharpe | Exposure | SPY matched | SPY B&H |
|---|---|---|---|---|---|---|---|---|---|---|
| 5m-break-2R-1555 **(primary)** | 39 | 56.4% | 1.55 | 0.261 | 5.3% | -2.2% | 0.45 | 0.3% | 0.3% | 112.8% |

#### Grid, build, short

| Config | Trades | Win | PF | Exp (R) | Total | Max DD | Sharpe | Exposure | SPY matched | SPY B&H |
|---|---|---|---|---|---|---|---|---|---|---|
| 5m-break-2R-1555 **(primary)** | 44 | 43.2% | 1.24 | 0.141 | 3.3% | -6.6% | 0.25 | 0.2% | 0.6% | 112.8% |

#### Grid, test, long

| Config | Trades | Win | PF | Exp (R) | Total | Max DD | Sharpe | Exposure | SPY matched | SPY B&H |
|---|---|---|---|---|---|---|---|---|---|---|
| 5m-break-2R-1555 **(primary)** | 19 | 36.8% | 1.03 | 0.036 | 0.2% | -2.7% | 0.04 | 0.1% | 0.2% | 96.5% |

#### Grid, test, short

| Config | Trades | Win | PF | Exp (R) | Total | Max DD | Sharpe | Exposure | SPY matched | SPY B&H |
|---|---|---|---|---|---|---|---|---|---|---|
| 5m-break-2R-1555 **(primary)** | 11 | 54.5% | 1.51 | 0.097 | 1.2% | -2.0% | 0.27 | 0.2% | -0.7% | 96.5% |


| Variant | Trades | Win | PF | Exp (R) | Total | Max DD | Sharpe | Exposure | SPY matched | SPY B&H |
|---|---|---|---|---|---|---|---|---|---|---|

#### Costs on primary, build

| Slippage/side | Trades | Win | PF | Exp (R) | Total | Max DD | Sharpe | Exposure | SPY matched | SPY B&H |
|---|---|---|---|---|---|---|---|---|---|---|
| 0.00% long | 41 | 56.1% | 1.80 | 0.365 | 8.2% | -2.1% | 0.62 | 0.3% | 0.4% | 112.8% |
| 0.00% short | 44 | 43.2% | 1.31 | 0.172 | 4.0% | -6.2% | 0.30 | 0.2% | 0.6% | 112.8% |
| 0.05% long | 39 | 56.4% | 1.55 | 0.261 | 5.3% | -2.2% | 0.45 | 0.3% | 0.3% | 112.8% |
| 0.05% short | 44 | 43.2% | 1.24 | 0.141 | 3.3% | -6.6% | 0.25 | 0.2% | 0.6% | 112.8% |
| 0.10% long | 39 | 56.4% | 1.46 | 0.225 | 4.6% | -2.3% | 0.39 | 0.3% | 0.3% | 112.8% |
| 0.10% short | 42 | 45.2% | 1.34 | 0.167 | 4.3% | -5.6% | 0.32 | 0.2% | 0.6% | 112.8% |
| 0.20% long | 38 | 52.6% | 1.25 | 0.143 | 2.7% | -2.6% | 0.23 | 0.3% | 0.3% | 112.8% |
| 0.20% short | 34 | 47.1% | 1.40 | 0.175 | 4.1% | -4.1% | 0.33 | 0.2% | 0.8% | 112.8% |


| Variant | Trades | Win | PF | Exp (R) | Total | Max DD | Sharpe | Exposure | SPY matched | SPY B&H |
|---|---|---|---|---|---|---|---|---|---|---|

#### Costs on primary, test

| Slippage/side | Trades | Win | PF | Exp (R) | Total | Max DD | Sharpe | Exposure | SPY matched | SPY B&H |
|---|---|---|---|---|---|---|---|---|---|---|
| 0.00% long | 19 | 36.8% | 1.08 | 0.061 | 0.5% | -2.5% | 0.09 | 0.1% | 0.2% | 96.5% |
| 0.00% short | 12 | 50.0% | 1.21 | 0.050 | 0.6% | -1.8% | 0.14 | 0.2% | -0.6% | 96.5% |
| 0.05% long | 19 | 36.8% | 1.03 | 0.036 | 0.2% | -2.7% | 0.04 | 0.1% | 0.2% | 96.5% |
| 0.05% short | 11 | 54.5% | 1.51 | 0.097 | 1.2% | -2.0% | 0.27 | 0.2% | -0.7% | 96.5% |
| 0.10% long | 18 | 38.9% | 1.12 | 0.071 | 0.8% | -2.1% | 0.13 | 0.1% | 0.2% | 96.5% |
| 0.10% short | 9 | 44.4% | 1.16 | -0.037 | 0.3% | -1.3% | 0.09 | 0.2% | -0.6% | 96.5% |
| 0.20% long | 17 | 41.2% | 1.19 | 0.091 | 1.1% | -2.0% | 0.19 | 0.1% | 0.2% | 96.5% |
| 0.20% short | 8 | 37.5% | 0.81 | -0.185 | -0.4% | -1.9% | -0.12 | 0.1% | -0.7% | 96.5% |


