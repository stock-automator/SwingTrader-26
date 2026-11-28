# Gap-up day trading tests, in plain English (28 Nov 2026)

**Bottom line:** none of the three strategies is worth real money. The best
made about 3% a year, while simply holding SPY doubled over the same years.
One pattern did keep showing up: **gap-ups on earnings days** behave
differently from other gap-ups. That is the one lead worth following, on
paper first.

All tests used a simulated $10,000 account, risked 1% per trade and never
held overnight. They cover 2016 to Nov 2026, split into a "build" period
(2016-2022) and a "test" period (2023-2026). A strategy only counts if it
works in both.

## What we tested

Every morning we made a shortlist of up to 5 stocks that gapped up at least
3% before the open on heavy premarket volume. The universe was S&P 500 stocks
as they were at the time, including ones later dropped, so failures are not
hidden.

| # | Strategy | How a trade works |
|---|---|---|
| 1 | **Open candle** | Watch the first 5-minute candle. Green: buy when price breaks its high. Red: short when price breaks its low. The stop is the other end of the candle, the target is 2x the risk, and you're out by 15:55. |
| 2 | **Premarket breakout** | If the stock opens below its premarket high, buy when it breaks that high in the first 15 minutes. Short the mirror case at the premarket low. The stop is the low (or high) since the open. |
| 3 | **Earnings gap-ups in small/mid caps** | Strategy 1, but only on earnings days, in about 1,200 smaller companies (including delisted ones). This was fresh data, used to check the earnings lead. |

## Results

| Strategy | Side | Trades | Avg per trade | Build | Test | Verdict |
|---|---|---|---|---|---|---|
| 1 Open candle (5-min) | Long | 778 | ~0R | -3.8% | -4.0% | No edge |
| 1 Open candle (5-min) | Short | 938 | +0.05 to +0.08R | +11.6% | +12.3% | Too thin: gone at 0.10% costs |
| 1 Open candle (15-min) | Both | 1,037 | ≤ 0R | mixed | mixed | Worse than 5-min |
| 2 Premarket breakout | Long | 618 | +0.07R, then -0.05R | +4.3% | -0.6% | No edge |
| 2 Premarket breakout | Short | 203 | ~0R | +0.3% | +1.5% | No edge |
| 3 Small/mid-cap earnings | Long | 58 | +0.26R, then +0.04R | +5.3% | +0.2% | Too few trades to judge |
| 3 Small/mid-cap earnings | Short | 55 | +0.14R, then +0.10R | +3.3% | +1.2% | Too few trades to judge |
| SPY buy and hold | | | | +112.8% | +96.5% | |

"R" is the amount risked on a trade. +0.1R means you make 10% of your risk on
average per trade. The strategy 2 trade counts (618 and 203) are from the
1-minute rerun, which is the definitive result; the 5-minute run took far fewer.

## Some real trades from the backtest (strategy 1)

- **CPB, 27 Feb 2019, long, won +2R.** Gapped up 3.3% and the first candle
  was green. Bought the break at $34.19 at 09:35 with the stop at $33.16. It
  reached the $36.22 target at 15:25: +$183.
- **LEN, 25 Jun 2019, short, won +2R.** Gapped up 3.6% and the first candle
  was red. Shorted at $51.73 at 09:35. The fade hit the $48.73 target at
  11:40: +$183.
- **NKE, 17 Nov 2026, long, lost -1R.** Bought the break at $40.51 at 09:35,
  and it fell back through the $39.65 stop in the same 5 minutes: -$64. Most
  losers look like this, a breakout that fails at once.
- **UNH, 20 Nov 2026, long, small loss.** Neither the target nor the stop
  was hit, and it closed at 15:55 for -0.8R (-$44). Nearly half of all trades
  end like this, at the close.
- **BIIB, 7 Jun 2021, short, lost -20R (-$1,676).** Shorted the fade at
  $287.86. The stock was then halted for its Alzheimer's drug approval and
  reopened far above the $295 stop. It was covered at $440. One trade cost
  13% of the account. **A stop does not protect you through a halt.**

## What we learned

1. **The obvious gap-up rules are crowded.** On big stocks the edge is a few
   hundredths of R per trade, smaller than realistic trading costs.
2. **Costs decide everything.** At 0.05% slippage per side, the open-candle
   short makes money. At 0.10% it doesn't. Real fills on opening breakouts are
   often worse than 0.05%.
3. **Bar size can fake a result.** With 5-minute bars the breakout result
   ranged from -0.14R to +0.36R, depending on guesses about what happened
   inside a bar. 1-minute bars settled it near zero. We now have 1-minute
   bars for every shortlist day.
4. **Earnings days are different.** In all three large-cap tests, earnings-day
   gap-ups made +0.07 to +0.41R per trade (mostly about +0.15R), in both
   directions. Gap-ups with no earnings were mostly at or below zero. We spotted this after seeing the data,
   though, so it still has to prove itself on new data.
5. **Survivorship matters.** Using today's stock list instead of the
   historical one changed the short result from +12% to +5%.
6. **Small caps need different risk rules.** 87% of small-cap earnings gaps
   had a first candle wider than our 3% risk cap, so they were skipped.
7. **Binary events can blow through stops** (BIIB). If we trade this live,
   avoid shorting into pending FDA or court decisions, or keep the size small.

## What I recommend next

Paper-trade **large-cap earnings-day gap-ups** forward, with the rules fixed
now (strategy 1 on earnings days only, longs and shorts). It will take about
6-12 months to get 100 trades. Alternatively, rerun the small-cap test with a
wider risk cap (for example 6%), decided before we look.

Data saved for future tests is listed in `docs/data-catalog.md`. It includes
10M premarket bars, 1-minute bars for every shortlist day, and small-cap
premarket bars around each earnings date. Detailed reports:
`docs/open-candle.md`, `docs/pm-breakout.md` and
`docs/earnings-gap-smallcap.md`.
