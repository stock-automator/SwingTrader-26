"""Forward paper journal for earnings-day gap-ups
(docs/specs/earnings-gap-forward-spec.md). No network: synthetic inputs."""

from __future__ import annotations

import pandas as pd
import pytest

from backend.app.quant.intraday.forward import (
    completed_session,
    earnings_day,
    format_day,
    update_journal,
    weekly_summary,
)

NY = "America/New_York"


def filings(rows):
    return pd.DataFrame(rows, columns=["form", "items", "acceptanceDateTime"])


def test_earnings_8k_between_prior_close_and_open_counts():
    f = filings(
        [
            ("8-K", "2.02,9.01", "2026-12-01T11:05:00.000Z"),  # 06:05 NY on the day
        ]
    )
    assert earnings_day(f, pd.Timestamp("2026-12-01"), pd.Timestamp("2026-11-30"))


def test_earnings_after_prior_close_counts_and_before_it_does_not():
    after = filings([("8-K", "2.02", "2026-11-30T21:10:00.000Z")])  # 16:10 NY prev day
    before = filings([("8-K", "2.02", "2026-11-30T20:30:00.000Z")])  # 15:30 NY prev day
    day, prev = pd.Timestamp("2026-12-01"), pd.Timestamp("2026-11-30")
    assert earnings_day(after, day, prev)
    assert not earnings_day(before, day, prev)


def test_after_close_amendments_and_other_items_do_not_count():
    day, prev = pd.Timestamp("2026-12-01"), pd.Timestamp("2026-11-30")
    # APH filed its 2026-10-28 earnings 8-K at 09:42 NY, after the open: day 0.
    assert earnings_day(
        filings([("8-K", "2.02", "2026-12-01T14:42:00.000Z")]), day, prev
    )
    assert not earnings_day(
        filings([("8-K", "2.02", "2026-12-01T21:05:00.000Z")]), day, prev
    )  # 16:05 NY: next session's news
    assert not earnings_day(
        filings([("8-K/A", "2.02", "2026-12-01T11:00:00.000Z")]), day, prev
    )
    assert not earnings_day(
        filings([("8-K", "5.02", "2026-12-01T11:00:00.000Z")]), day, prev
    )
    assert not earnings_day(filings([]), day, prev)


def test_completed_session_waits_for_the_close_in_new_york():
    sessions = pd.DatetimeIndex(["2026-11-27", "2026-11-30", "2026-12-01"])
    # 20:00 London = 15:00 New York: today's session is not finished.
    now = pd.Timestamp("2026-12-01 20:00", tz="Europe/London")
    assert completed_session(sessions, now) == pd.Timestamp("2026-11-30")
    assert completed_session(sessions, pd.Timestamp("2026-12-01 16:20", tz=NY)) == (
        pd.Timestamp("2026-12-01")
    )


def trade(ticker, pnl, r, direction="long"):
    return {
        "ticker": ticker,
        "direction": direction,
        "pnl": pnl,
        "r_multiple": r,
        "entry": 100.0,
        "stop": 99.0,
        "exit": 100.0 + r,
        "exit_reason": "eod",
        "entry_time": "09:35",
        "exit_time": "15:55",
        "shares": 10,
    }


def test_journal_is_idempotent_per_day_and_compounds_in_date_order():
    j = update_journal({}, "2026-12-02", [{"ticker": "B"}], [trade("B", -50.0, -0.5)])
    j = update_journal(j, "2026-12-01", [{"ticker": "A"}], [trade("A", 100.0, 1.0)])
    j = update_journal(j, "2026-12-01", [{"ticker": "A"}], [trade("A", 100.0, 1.0)])
    assert list(j["days"]) == ["2026-12-01", "2026-12-02"]
    assert j["days"]["2026-12-01"]["equity_after"] == pytest.approx(10_100.0)
    assert j["days"]["2026-12-02"]["equity_before"] == pytest.approx(10_100.0)
    assert j["equity"] == pytest.approx(10_050.0)
    assert j["trades"] == 2


def test_format_day_lists_shortlist_and_trades():
    day = {
        "shortlist": [{"ticker": "A", "pm_gap": 0.05, "pm_rvol": 3.0}],
        "trades": [trade("A", 100.0, 1.0)],
        "equity_after": 10_100.0,
    }
    text = format_day("2026-12-01", day)
    assert "A" in text and "+1.00R" in text and "10,100" in text
    assert "paper" in text.lower()


def test_weekly_summary_counts_and_running_expectancy():
    j = update_journal({}, "2026-11-30", [], [trade("A", 100.0, 1.0)])
    j = update_journal(j, "2026-12-01", [], [trade("B", -100.0, -1.0, "short")])
    j = update_journal(j, "2026-12-03", [], [trade("C", 200.0, 2.0)])
    text = weekly_summary(j, pd.Timestamp("2026-12-04"))
    assert "3 trades" in text and "+0.67R" in text and "of 100" in text


def test_breakout_trades_are_stored_but_not_compounded():
    j = update_journal(
        {}, "2026-12-01", [], [trade("A", 100.0, 1.0)], breakout=[trade("A", 50.0, 0.5)]
    )
    assert j["days"]["2026-12-01"]["breakout_trades"][0]["pnl"] == 50.0
    assert j["equity"] == pytest.approx(10_100.0)


def test_weekly_summary_counts_only_that_week():
    j = update_journal({}, "2026-12-01", [], [trade("A", 100.0, 1.0)])
    j = update_journal(j, "2026-12-08", [], [trade("B", 100.0, 1.0)])
    text = weekly_summary(j, pd.Timestamp("2026-12-04"))
    assert "This week: 1 trades" in text
