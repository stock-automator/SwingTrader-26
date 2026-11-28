# Spec draft: premarket high/low breakout + earnings gap-up test (Gate 1)

Status: DRAFT, 2026-11-28. No code until A approves.

## A. Premarket high/low breakout (A's idea)

Same shortlist as the open-candle test: gap ≥ 3%, ≥ $5, ADV ≥ 1M, premarket
volume ≥ 100k, RVOL ≥ 2x, point-in-time S&P 500, top 5 by RVOL. Data is
already on disk (premarket 5-min bars and 5-min bars for every shortlist day).

Proposed rules (pre-registered):

1. PM high / PM low = highest high / lowest low of the 04:00-09:25 bars.
2. **Long**: the stock opens below PM high, and a 5-min bar starting
   09:30-09:40 trades above PM high. Fill at PM high (or the bar's open if it
   gaps through) + slippage.
3. **Short**: the stock opens above PM low, and a bar starting 09:30-09:40
   trades below PM low. Fill at PM low (or the open) - slippage.
4. If both levels break inside the 15 minutes, take the first; a bar that
   touches both is skipped (order unknown).
5. **Stop**: the low (long) / high (short) of the bars from 09:30 to the entry
   bar, i.e. the opening range so far. Alternative: the other PM level (often
   too wide on a 3%+ gapper). Skip if risk is outside 0.2-3% of the price.
6. Targets 2R and 3R; exit at 15:55 (11:30 time stop as a variant).
7. Same portfolio and costs as before: 1% risk, 25% cap, max 3 open, 0.05%
   per side (0.10% stress), build 2016-2022 / test 2023-2026, plus the
   earnings tag and the today's-universe comparison.

Prior: this is close to the 5-min break entry we just tested, with PM high/low
instead of the first candle's high/low. Expect a similar, thin result.

## B. Earnings-day gap-ups (the lead from the last test)

We've seen 2016-2026 large caps, so they can't confirm it. Two fresh-data options:

- **B1. Small/mid caps 2017-2026** (data/raw_broad, ~7,200 stocks, earnings
  dates in `_events.parquet`). Needs premarket bars for them: about 25k
  requests, ~3 h. Costs are higher and borrow is harder in small caps.
- **B2. Forward paper test** on large caps from now, logged daily by the
  Hermes paper bot. Clean, but needs ~6-12 months for ~100 trades.

Rules to fix before looking: shortlist as above plus an earnings release that
morning or the prior evening (EDGAR 8-K 2.02); primary = 5-min candle, break
entry, 2R, 15:55, long and short separately.

## Questions for A

1. Stop for A: opening range so far (my pick), or the opposite PM level?
2. "Opens lower than PM high": I read it as the 09:30 open below PM high.
   Same mirrored for shorts?
3. B: small/mid caps (B1), forward paper (B2), or both?
4. Shorts: does your Trading 212 account allow shorting (CFD) or long only?

## Gate 1 (2026-11-28) and pre-registration for B1

A: "Use best judgement and yes short and long". Chosen: stop = opening range
so far (opposite PM level as a variant), "opens lower" = 09:30 open below PM
high (mirrored for shorts), longs and shorts, B1 (small/mid caps) now.

B1 rules, fixed before any small/mid-cap result is seen:
- Universe: `data/raw_broad` EDGAR-classified common stocks, active and
  delisted, minus every universe.json and past S&P 500 symbol.
- Day: an earnings day 0 (`data/raw_broad/_events.parquet`).
- Shortlist: premarket gap ≥ 3%, traded (unadjusted) open ≥ $5, 20-day ADV
  ≥ 1M, premarket volume ≥ 100k, premarket RVOL ≥ 2x; top 5 by RVOL.
- Primary: open-candle 5-min, break entry, 2R, 15:55 exit, long and short
  judged separately; same portfolio. Costs 0.05% per side, stress 0.10% and
  0.20% (small caps trade wider). Build 2016-2022, test 2023-2026.
- Bars: Alpaca SIP, all-adjusted (to match `raw_broad` daily closes);
  premarket fetched only for each event's day and its 20 prior sessions.
