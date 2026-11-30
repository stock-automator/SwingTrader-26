"""Weekly scorecard: each live paper sleeve against its backtest, with a
verdict whose thresholds were fixed before any live result (2026-11-30).

- Momentum sleeve: "too early" for its first 6 months, then "on track" while
  its return since start is within 5 points of SPY's, "watch" within 15,
  else "review". Backtest (2023-26 test): 33.5% a year vs SPY 17.8%,
  max drawdown -39%.
- Earnings gap-up forward journal: "too early" under 30 trades, then
  "on track" at an average of at least +0.05R, "review" below -0.05R once
  50 trades are in, else "watch". Backtest: +0.14R a trade (in-sample).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

MOMENTUM_MONTHS = 6
EARNINGS_MIN_TRADES = 30
EARNINGS_REVIEW_TRADES = 50
EARNINGS_TARGET = 100


@dataclass(frozen=True)
class SleeveCheck:
    name: str
    live: str
    expected: str
    verdict: str


def _pct(x) -> str:
    return "n/a" if x is None else f"{x:+.1%}"


def momentum_check(status: dict, today: date) -> SleeveCheck:
    """`status` as `execution.momentum_sleeve.sleeve_status` returns it."""
    expected = "backtest 2023-26: +33.5%/yr vs SPY +17.8%, max DD -39%"
    name = "Momentum sleeve"
    if not status.get("tickers") or not status.get("start"):
        return SleeveCheck(name, "no holdings yet", expected, "not started")
    ret, spy = status.get("return"), status.get("spy_return")
    live = f"{_pct(ret)} since {status['start']} vs SPY {_pct(spy)}"
    start = date.fromisoformat(str(status["start"])[:10])
    months = (today.year - start.year) * 12 + today.month - start.month
    if months < MOMENTUM_MONTHS:
        return SleeveCheck(
            name, live, expected, f"too early ({months} of {MOMENTUM_MONTHS} months)"
        )
    if ret is None or spy is None:
        return SleeveCheck(name, live, expected, "watch")
    gap = ret - spy
    verdict = "on track" if gap >= -0.05 else "watch" if gap >= -0.15 else "review"
    return SleeveCheck(name, live, expected, verdict)


def earnings_check(journal: dict) -> SleeveCheck:
    """`journal` is `data/reports/earnings_gap_forward.json`."""
    rs = [
        float(t["r_multiple"])
        for day in (journal.get("days") or {}).values()
        for t in day.get("trades", [])
    ]
    n = len(rs)
    exp = sum(rs) / n if n else 0.0
    live = f"{n} of {EARNINGS_TARGET} trades, avg {exp:+.2f}R"
    expected = "backtest +0.14R/trade (found in-sample)"
    name = "Earnings gap-ups (forward)"
    if n < EARNINGS_MIN_TRADES:
        verdict = f"too early ({n} of {EARNINGS_MIN_TRADES} trades)"
    elif exp >= 0.05:
        verdict = "on track"
    elif exp < -0.05 and n >= EARNINGS_REVIEW_TRADES:
        verdict = "review"
    else:
        verdict = "watch"
    return SleeveCheck(name, live, expected, verdict)


def scorecard_lines(checks: list[SleeveCheck]) -> list[str]:
    lines = ["", "Scorecard vs backtest"]
    for c in checks:
        lines.append(f"{c.name}: {c.verdict.upper()} - {c.live} ({c.expected})")
    lines.append("Mean reversion: paused since 2026-11-29 (trails SPY)")
    return lines
