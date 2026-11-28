# Spec draft: forward paper test of earnings-day gap-ups (Gate 1)

Status: APPROVED 2026-11-28 (A: "Yes"): shadow journal + Telegram.

## Goal

Find out on data nobody has seen yet whether earnings-day gap-ups in large
caps have an edge, using rules frozen today. Pass bar, unchanged: positive
expectancy after costs on at least 100 trades, beating exposure-matched SPY.
Paper only.

## Frozen rules (from the backtests, nothing new)

- Universe: today's S&P 500 + Nasdaq-100 (`config/universe.json`), refreshed
  by the existing universe sync.
- Shortlist at 09:30 ET: premarket gap ≥ 3%, price ≥ $5, ADV ≥ 1M,
  premarket volume ≥ 100k, RVOL ≥ 2x, **and an earnings release** (an EDGAR 8-K
  item 2.02 with that session as day 0, as in the backtest; the 8-K often
  lands after the open even when the release came before it). Top 5 by RVOL.
- Trade: open-candle primary. First 5-minute candle green → long on a break
  of its high, red → short on a break of its low, before 11:00. Stop at the
  other end, 2R target, out at 15:55. 1% risk, 25% cap, max 3 open, 0.2-3% risk band.
- Logged alongside, not judged: the premarket-breakout trade on the same days.

## Two ways to run it (my recommendation: A first)

- **A. Shadow journal (recommended).** At 16:30 ET each weekday, a script
  pulls that day's premarket and 1-minute bars from Alpaca, applies the
  frozen rules and appends every shortlisted name and trade to
  `data/reports/earnings_gap_forward.json`. A Telegram line goes out when there
  is a trade, plus a weekly summary. No orders, so nothing can misfire. Fills
  are simulated with 0.05% slippage on 5-minute bars, the same method as the
  backtest. The premarket breakout is logged on 1-minute bars.
- **B. Live paper orders.** At 09:35 ET, place Alpaca paper bracket orders
  (stop-entry, stop and target) through the existing executor guards. This
  gives real paper fills and slippage, but it needs the Mac awake at 09:30-16:00
  ET, order code and a `/security-review`. It would be worth adding later if A
  shows promise.

## Expected pace

About 1 qualifying trade a week. The backtest had ~65 earnings-day trades a
year, longs and shorts together, so expect ~100 trades in about 18 months. A monthly check-in reports the count and the running
expectancy, with no rule changes until 100 trades.

## Questions for A

1. Run it as A (shadow journal, my pick), B (paper orders), or both?
2. Is Telegram OK for trade alerts plus a weekly summary?
