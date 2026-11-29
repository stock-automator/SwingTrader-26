# Spec draft: use more capital on A+ setups (Gate 1)

Status: DRAFT, 2026-11-29. Paper only. Touches sizing and orders, so it is
the full tier, with `/security-review`.

## Where the money sits today (paper account)

- **Momentum sleeve:** about $14.5k, 10 names equal-weight. Its first
  rebalance is Mon 1 Dec at 14:35 UK. The November "miss" was by design: the
  sleeve went live on 24 Nov, after the 10th-of-month cut-off. A dry run for
  December ranks fine now that the 27 Nov bar is cached.
- **Swing shortlist:** risks 1-2% per trade, at most 6 positions and 6% total
  open risk. Its live strategy (z-score mean reversion) **trails SPY** in its
  own scorecard (+51.5% vs +88.3% at the same exposure). It is also blocked
  today by the volatility regime.
- **Everything else is cash.**

## The quant rule: size by measured edge, not by how good a chart looks

"A+" has to mean "a bucket of setups whose tested expectancy is clearly
higher", or bigger size only means bigger losses. Proposal:

1. **Grade from evidence.** For each live strategy, backtest its setups by
   score bucket (top 20% vs the rest by its own ranking score). A bucket is A+
   only if its expectancy after costs is at least 1.5x the strategy average in
   **both** build and test, with 50+ trades per period.
2. **Size.** Base risk 1%. A+ risk 2%. Never more than a quarter-Kelly of the
   bucket's measured edge. Per-position cap 25% → 35% for A+. Total open risk
   cap 6% → 8%.
3. **Kill switch.** If the paper book is down 10% from its peak, all sizing
   drops back to base until A reviews it.
4. **Only strategies with an edge get A+.** Today that means the momentum
   sleeve (beat SPY out of sample). The earnings gap-up joins once its forward
   test passes. The swing mean-reversion picks stay at base, or are switched
   off, unless their top bucket passes rule 1.

## The bigger lever: idle cash

Most of the account earns nothing. The largest, best-evidenced change is not
A+ sizing. It is to decide what idle cash does. Options, for A to choose:

- **a.** Leave it in cash (today).
- **b.** Hold an index ETF (e.g. SPY) with the idle cash, sold down
  automatically when a strategy needs room.
- **c.** Give the momentum sleeve a bigger share (it beat SPY, but with a -39%
  drawdown).

This is a choice about A's goals and risk tolerance, not a coding decision.

## Questions for A

1. OK to define A+ by tested score buckets (rule 1), rather than by a
   hand-picked checklist?
2. Risk levels: 1% base / 2% A+, 8% total open-risk cap, 10% kill switch?
3. Idle cash: a, b or c?
4. Turn the swing mean-reversion picks off, since they trail SPY?
