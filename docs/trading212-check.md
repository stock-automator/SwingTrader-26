# What Trading 212 can do for our strategies (checked 2026-11-30)

Sources: the Trading 212 Public API docs and Help Centre, plus reviews (links
at the end). Fee and API details change, so recheck before real money.

| Question | Answer | What it means for us |
|---|---|---|
| Is there an API? | Yes, the **Public API (beta)**, for **Invest and Stocks ISA** accounts only. No CFD or SIPP. There is a demo (paper) environment. | Automation is possible, but only long-only cash accounts. |
| Order types via the API? | The official docs say **market orders only** for live money. A community post says limit, stop and stop-limit now work too. Not confirmed. | Breakout entries need stop orders. If only market orders work, entries must be timed by our own code, which adds slippage. |
| Can it short? | **No** in Invest/ISA. Shorting needs the **CFD account**, which has no API, is leveraged, and charges spreads, overnight fees and about 0.5% FX on results. | **Every short side we tested cannot be run automatically at Trading 212.** That includes the open-candle short and the earnings-gap shorts, which were half the earnings result. |
| Costs? | No commission. **0.15% FX fee per conversion** when the stock's currency differs from the account currency. | If your account is in GBP, every US round trip costs **0.30%** in FX on top of slippage. Our day-trade edges vanish at about 0.20% per side, so they **cannot survive that**. The momentum sleeve trades monthly, so it is barely affected. |
| Safety | The API is **not idempotent**: a retried request can create a duplicate order. | Any T212 executor needs order-id checks before retries. |

## What this changes

1. **Day-trading earnings gaps at T212: long side only, and only in a USD
   balance.** The forward journal keeps logging both sides for the research,
   but only the long half could ever be traded there.
2. **Momentum and trend/risk-parity sleeves fit T212 well.** They are long-only,
   trade monthly and pay low FX costs. This is the strongest argument for
   making them the core.
3. **Our cost model should match your account.** The repo assumes no FX
   conversions (`FX_CONVERSIONS_PER_ROUND_TRIP=0`, a USD balance). If you hold
   GBP and convert on each trade, it should be 2.

## Answered

**Corrected 2026-12-01:** A pays the GBP->USD conversion, so each US round
trip costs about 0.30% in FX. `.env` now sets
`FX_CONVERSIONS_PER_ROUND_TRIP=2`, so reports net it out. With 0.05% slippage
that is about 0.20% per side, which is where the earnings gap-up edge went to
zero in the backtest. Monthly momentum pays it about 10 times a year, which
is small next to its edge. Holding a USD balance (converting once) would
remove most of it.

## Sources

- [Trading 212 Public API docs](https://docs.trading212.com/)
- [API limitations](https://docs.trading212.com/api/section/general-information/api-limitations)
- [Equity orders](https://docs.trading212.com/api/equity-orders)
- [Community: current API functionality](https://community.trading212.com/t/current-api-functionaliy/90129)
- [Community: short selling](https://community.trading212.com/t/short-selling-on-trading-2121/27346/12)
- [Costs and Charges Disclosure](https://www.trading212.com/legal-documentation/uk/common/Costs-and-Charges-Disclosure_EN.pdf)
- [Wise: Trading 212 fees](https://wise.com/gb/blog/trading-212-fees)
- [Finder review](https://www.finder.com/uk/share-trading/share-trading-reviews/trading-212-review)
