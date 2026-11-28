# Earnings-only gap-up portfolio (2026-11-28)

Run: `python scripts/earnings_only_backtest.py run`. Raw numbers are in
`data/reports/earnings_only.json`. The rules are exactly those of the forward
test (`docs/specs/earnings-gap-forward-spec.md`), applied to 2016 to
2026-11-25 large caps.

## Verdict (quant view, not a sales pitch)

This is the strongest result we have, but it is **not proven, and not worth
real money yet.**

A single $10k book that holds longs and shorts:

| Period | Trades | Win | Avg per trade | t-stat | Return | Max DD | SPY B&H |
|---|---|---|---|---|---|---|---|
| 2016-22 | 489 | 48.1% | +0.12R | 2.3 | +21.5% | -5.0% | +112.8% |
| 2023-26 | 246 | 53.7% | +0.16R | 2.4 | +18.8% | -4.1% | +96.5% |
| All 11 yrs | 735 | 49.9% | +0.14R | 3.3 | +44.4% | -5.0% | +318.0% |

**What holds up**

- It is positive in both periods. The 2023-26 period alone gives t = 2.4.
- It made money in 9 of 11 years. The losing years were -0.5% (2018) and
  -0.9% (2021).
- 1-minute bars confirm it (+0.14R / +0.16R), so it is not an artifact of
  5-minute bars.
- Dropping the 3 biggest winners in each cell still leaves +0.11R / +0.14R.
- Today's universe (survivorship-biased) gives a similar +0.09R / +0.14R.
- Both sides contribute. Shorts (fading a red first candle) are stronger, at
  +0.15R / +0.16R; longs are +0.10R / +0.16R.

**What argues against it**

- **It was found in this data.** We looked at many cuts across three tests,
  and "earnings days" is the one that worked. That makes the t-stats look
  better than they are. A fair discount puts this closer to "promising" than
  "significant".
- **The returns are small.** That is about 3.4% a year on 4% average
  exposure, against SPY's 318%. It only makes sense as a small side strategy
  that doesn't track the market (exposure-matched SPY is about 0%), not as a
  replacement for holding the index.
- **Costs decide it.** At 0.10% slippage per side it falls to +7.8% / +8.3%.
  At 0.20% it is about zero. Large-cap fills at the open on earnings days are
  probably 0.03-0.10%, so the edge survives only with good execution.
- **Event risk.** Shorting earnings gappers exposes you to halts and gaps
  through the stop. One Biogen trade lost 20R in the wider test.

**Decision:** keep it on forward paper (already running). Judge it after
100 forward trades. My proposed bar: average above +0.05R after 0.05% costs and at least 9
months without a drawdown worse than -10%. If it passes, the next step is a
small real-money test with limit orders to control slippage, which A would
sign off.

## Rules

- Universe: point-in-time S&P 500 members.
- Day: an earnings day 0 (EDGAR 8-K item 2.02), applied before ranking.
- Shortlist: premarket gap ≥ 3%, ≥ $5, ADV ≥ 1M, premarket volume ≥ 100k,
  RVOL ≥ 2x. Top 5 by RVOL.
- Trade: first 5-minute candle green → long on a break of its high, red →
  short on a break of its low, before 11:00. Stop at the other end, 2R
  target, out at 15:55.
- Sizing: 1% risk, 25% cap, max 3 open, whole shares.
- Costs: 0.05% slippage per side.

Status counts: 742 traded, 554 skipped for risk over 3%, 193 no break,
75 doji and 4 data mismatches, out of 1,568 shortlist rows.

Bug found and fixed before these numbers: the first 1-minute run used the
first 1-minute bar as "the 5-minute candle". The candle is now built from
five 1-minute bars (`OCParams.bar_minutes`, test
`test_one_minute_bars_build_the_same_5_minute_candle`).

## Full table (script output)

| Run | Period | Side | Trades | /yr | Win | Exp R | t | ex-top3 | Total | Max DD | Sharpe | Exposure | SPY matched | SPY B&H |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| primary | build | both | 489 | 70 | 48.1% | 0.121 | 2.33 | 0.110 | 21.5% | -5.0% | 0.64 | 3.8% | -0.2% | 112.8% |
| primary | build | long | 223 | 32 | 47.5% | 0.099 | 1.29 | 0.073 | 4.4% | -6.9% | 0.22 | 1.7% | 3.0% | 112.8% |
| primary | build | short | 269 | 39 | 48.7% | 0.146 | 2.07 | 0.125 | 17.2% | -3.9% | 0.68 | 2.1% | -2.6% | 112.8% |
| primary | test | both | 246 | 63 | 53.7% | 0.161 | 2.40 | 0.138 | 18.8% | -4.1% | 1.10 | 4.0% | -1.0% | 96.5% |
| primary | test | long | 122 | 31 | 50.8% | 0.155 | 1.63 | 0.109 | 5.8% | -3.2% | 0.52 | 2.0% | 1.6% | 96.5% |
| primary | test | short | 125 | 32 | 56.0% | 0.164 | 1.74 | 0.119 | 11.8% | -3.2% | 0.94 | 2.0% | -2.6% | 96.5% |
| primary | all | both | 735 | 67 | 49.9% | 0.135 | 3.27 | 0.127 | 44.4% | -5.0% | 0.79 | 3.9% | -1.1% | 318.0% |
| primary | all | long | 345 | 32 | 48.7% | 0.119 | 1.99 | 0.102 | 10.6% | -6.9% | 0.33 | 1.8% | 4.7% | 318.0% |
| primary | all | short | 394 | 36 | 51.0% | 0.152 | 2.68 | 0.138 | 30.9% | -3.9% | 0.77 | 2.1% | -5.1% | 318.0% |
| slip_0.10 | build | both | 483 | 69 | 46.4% | 0.064 | 1.24 | 0.052 | 7.8% | -6.6% | 0.26 | 3.8% | 0.1% | 112.8% |
| slip_0.10 | build | long | 219 | 31 | 46.1% | 0.044 | 0.57 | 0.017 | -1.5% | -11.6% | -0.06 | 1.7% | 3.2% | 112.8% |
| slip_0.10 | build | short | 267 | 38 | 46.8% | 0.087 | 1.25 | 0.065 | 10.3% | -4.2% | 0.43 | 2.1% | -2.6% | 112.8% |
| slip_0.10 | test | both | 239 | 61 | 51.9% | 0.098 | 1.49 | 0.074 | 8.3% | -4.7% | 0.55 | 4.0% | -0.4% | 96.5% |
| slip_0.10 | test | long | 120 | 31 | 50.0% | 0.111 | 1.18 | 0.063 | 3.2% | -4.4% | 0.30 | 2.0% | 2.1% | 96.5% |
| slip_0.10 | test | short | 120 | 31 | 53.3% | 0.083 | 0.90 | 0.035 | 4.9% | -3.5% | 0.45 | 2.0% | -2.5% | 96.5% |
| slip_0.10 | all | both | 722 | 66 | 48.2% | 0.075 | 1.85 | 0.067 | 17.8% | -6.6% | 0.37 | 3.9% | -0.3% | 318.0% |
| slip_0.10 | all | long | 339 | 31 | 47.5% | 0.067 | 1.14 | 0.050 | 1.7% | -11.6% | 0.07 | 1.8% | 5.4% | 318.0% |
| slip_0.10 | all | short | 387 | 36 | 48.8% | 0.085 | 1.53 | 0.071 | 16.3% | -4.2% | 0.45 | 2.1% | -5.0% | 318.0% |
| slip_0.20 | build | both | 463 | 66 | 43.2% | -0.030 | -0.59 | -0.043 | -8.9% | -14.0% | -0.29 | 3.7% | -0.7% | 112.8% |
| slip_0.20 | build | long | 205 | 29 | 43.4% | -0.048 | -0.63 | -0.077 | -8.4% | -13.5% | -0.44 | 1.6% | 3.7% | 112.8% |
| slip_0.20 | build | short | 260 | 37 | 43.5% | -0.010 | -0.15 | -0.033 | 0.1% | -8.9% | 0.02 | 2.1% | -3.7% | 112.8% |
| slip_0.20 | test | both | 224 | 58 | 49.6% | 0.030 | 0.45 | 0.004 | 1.2% | -7.0% | 0.10 | 3.8% | -0.7% | 96.5% |
| slip_0.20 | test | long | 109 | 28 | 45.9% | 0.063 | 0.65 | 0.011 | 1.0% | -6.6% | 0.11 | 1.8% | 1.7% | 96.5% |
| slip_0.20 | test | short | 116 | 30 | 52.6% | -0.004 | -0.05 | -0.056 | -0.0% | -4.6% | 0.01 | 2.0% | -2.4% | 96.5% |
| slip_0.20 | all | both | 687 | 63 | 45.3% | -0.011 | -0.26 | -0.019 | -7.7% | -14.0% | -0.16 | 3.8% | -1.4% | 318.0% |
| slip_0.20 | all | long | 314 | 29 | 44.3% | -0.009 | -0.15 | -0.028 | -7.2% | -13.5% | -0.24 | 1.7% | 5.5% | 318.0% |
| slip_0.20 | all | short | 376 | 35 | 46.3% | -0.008 | -0.15 | -0.024 | 0.1% | -8.9% | 0.02 | 2.1% | -6.0% | 318.0% |
| bars_1m | build | both | 489 | 70 | 49.1% | 0.143 | 2.77 | 0.132 | 28.9% | -4.8% | 0.83 | 3.9% | -0.8% | 112.8% |
| bars_1m | build | long | 221 | 32 | 49.3% | 0.115 | 1.50 | 0.089 | 6.2% | -6.6% | 0.31 | 1.7% | 3.1% | 112.8% |
| bars_1m | build | short | 269 | 39 | 49.1% | 0.172 | 2.44 | 0.151 | 21.8% | -3.8% | 0.84 | 2.2% | -3.6% | 112.8% |
| bars_1m | test | both | 245 | 63 | 52.7% | 0.157 | 2.35 | 0.135 | 17.9% | -3.9% | 1.05 | 4.0% | -0.9% | 96.5% |
| bars_1m | test | long | 123 | 32 | 50.4% | 0.141 | 1.50 | 0.095 | 5.0% | -2.9% | 0.45 | 2.0% | 1.7% | 96.5% |
| bars_1m | test | short | 123 | 32 | 54.5% | 0.171 | 1.81 | 0.126 | 11.7% | -3.0% | 0.93 | 2.0% | -2.5% | 96.5% |
| bars_1m | all | both | 734 | 67 | 50.3% | 0.148 | 3.60 | 0.140 | 52.0% | -4.8% | 0.90 | 4.0% | -1.6% | 318.0% |
| bars_1m | all | long | 344 | 32 | 49.7% | 0.124 | 2.09 | 0.108 | 11.9% | -6.6% | 0.37 | 1.8% | 4.9% | 318.0% |
| bars_1m | all | short | 392 | 36 | 50.8% | 0.171 | 3.03 | 0.157 | 35.6% | -3.8% | 0.86 | 2.1% | -6.0% | 318.0% |
| current_universe | build | both | 480 | 69 | 46.2% | 0.088 | 1.67 | 0.076 | 13.7% | -6.3% | 0.44 | 3.7% | 3.7% | 112.8% |
| current_universe | build | long | 214 | 31 | 44.9% | 0.057 | 0.73 | 0.029 | 1.4% | -5.7% | 0.08 | 1.6% | 3.4% | 112.8% |
| current_universe | build | short | 268 | 38 | 47.8% | 0.122 | 1.74 | 0.101 | 13.4% | -4.5% | 0.56 | 2.1% | 0.7% | 112.8% |
| current_universe | test | both | 248 | 64 | 52.8% | 0.142 | 2.13 | 0.119 | 16.4% | -4.1% | 0.98 | 4.0% | -1.1% | 96.5% |
| current_universe | test | long | 121 | 31 | 50.4% | 0.127 | 1.35 | 0.080 | 4.3% | -3.5% | 0.41 | 2.0% | 1.1% | 96.5% |
| current_universe | test | short | 128 | 33 | 54.7% | 0.153 | 1.63 | 0.109 | 10.9% | -3.2% | 0.87 | 2.1% | -2.2% | 96.5% |
| current_universe | all | both | 728 | 67 | 48.5% | 0.106 | 2.57 | 0.098 | 31.6% | -6.3% | 0.61 | 3.8% | 2.5% | 318.0% |
| current_universe | all | long | 335 | 31 | 46.9% | 0.082 | 1.36 | 0.065 | 5.8% | -5.7% | 0.19 | 1.7% | 4.5% | 318.0% |
| current_universe | all | short | 396 | 36 | 50.0% | 0.132 | 2.34 | 0.118 | 25.4% | -4.5% | 0.66 | 2.1% | -1.5% | 318.0% |

Yearly returns and exits (all years):

```
both yearly {2016: 2.5, 2017: 7.6, 2018: -0.5, 2019: 2.0, 2020: 3.8, 2021: -0.9, 2022: 5.5, 2023: 5.3, 2024: 6.7, 2025: 2.3, 2026: 3.4} {'eod': 353, 'stop': 258, 'target': 124}
long yearly {2016: 4.0, 2017: 3.3, 2018: -3.0, 2019: 3.4, 2020: -0.3, 2021: -4.3, 2022: 1.5, 2023: 4.4, 2024: 1.4, 2025: -1.1, 2026: 1.2} {'eod': 165, 'stop': 121, 'target': 59}
short yearly {2016: -1.4, 2017: 4.3, 2018: 2.2, 2019: -1.2, 2020: 4.6, 2021: 3.5, 2022: 4.3, 2023: 0.8, 2024: 5.3, 2025: 3.3, 2026: 1.9} {'eod': 190, 'stop': 138, 'target': 66}
```
