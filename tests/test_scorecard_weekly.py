"""Weekly scorecard: each live sleeve against its backtest, with a verdict
fixed in advance (docs/specs/aplus-sizing-spec.md, 2026-11-30)."""

from __future__ import annotations

from datetime import date

from backend.app.reports.scorecard import (
    earnings_check,
    momentum_check,
    scorecard_lines,
)


def status(ret, spy, start="2026-12-01", tickers=("A",)):
    return {"tickers": list(tickers), "return": ret, "spy_return": spy, "start": start}


def test_momentum_not_started_and_too_early():
    assert momentum_check(status(None, None, None, ()), date(2026, 12, 5)).verdict == (
        "not started"
    )
    c = momentum_check(status(0.02, 0.01), date(2027, 3, 1))
    assert c.verdict.startswith("too early") and "3 of 6 months" in c.verdict
    assert "+2.0%" in c.live and "SPY +1.0%" in c.live


def test_momentum_verdicts_after_six_months():
    d = date(2027, 7, 1)
    assert momentum_check(status(0.10, 0.12), d).verdict == "on track"
    assert momentum_check(status(0.00, 0.12), d).verdict == "watch"
    assert momentum_check(status(-0.10, 0.12), d).verdict == "review"


def trades(*rs):
    return {"days": {"2026-12-01": {"trades": [{"r_multiple": r} for r in rs]}}}


def test_earnings_verdicts_by_trade_count_and_expectancy():
    assert earnings_check({}).verdict == "too early (0 of 30 trades)"
    assert earnings_check(trades(*([0.2] * 29))).verdict.startswith("too early")
    assert earnings_check(trades(*([0.1] * 30))).verdict == "on track"
    assert earnings_check(trades(*([0.0] * 30))).verdict == "watch"
    assert earnings_check(trades(*([-0.2] * 40))).verdict == "watch"
    assert earnings_check(trades(*([-0.2] * 50))).verdict == "review"
    c = earnings_check(trades(1.0, -1.0, 0.5))
    assert "3 of 100 trades" in c.live and "+0.17R" in c.live


def test_lines_include_every_sleeve_and_the_paused_one():
    lines = scorecard_lines(
        [momentum_check(status(0.02, 0.01), date(2027, 3, 1)), earnings_check({})]
    )
    text = "\n".join(lines)
    assert "Scorecard" in text and "Momentum" in text and "Earnings" in text
    assert "backtest" in text and "Mean reversion: paused" in text
