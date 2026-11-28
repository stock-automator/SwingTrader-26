"""Forward paper journal for earnings-day gap-ups
(docs/specs/earnings-gap-forward-spec.md).

Pure helpers for `scripts/earnings_gap_forward.py`: which session is
finished, whether a company's earnings 8-K (item 2.02) has that session as
day 0, and the JSON journal with its Telegram texts. The
journal holds one entry per session, replaced on a rerun, and compounds
equity in date order from `START_EQUITY`.
"""

from __future__ import annotations

import pandas as pd

from backend.app.data.edgar import earnings_filings

NY = "America/New_York"
START_EQUITY = 10_000.0
TARGET_TRADES = 100
#: The daily session counts as finished this long after 16:00 New York.
SETTLE = pd.Timedelta(minutes=15)


def completed_session(sessions: pd.DatetimeIndex, now: pd.Timestamp) -> pd.Timestamp:
    """The latest session in `sessions` whose 16:00 New York close plus
    `SETTLE` is at or before `now`, judged on New York time."""
    ny = now.tz_convert(NY)
    for day in sorted(sessions, reverse=True):
        close = pd.Timestamp(f"{day.date()} 16:00", tz=NY) + SETTLE
        if close <= ny:
            return pd.Timestamp(day)
    raise ValueError("no finished session")


def earnings_day(
    filings: pd.DataFrame, day: pd.Timestamp, prev_day: pd.Timestamp
) -> bool:
    """An original 8-K listing item 2.02 whose day 0 is `day`: accepted after
    the prior session's 16:00 and before 16:00 on `day` (New York time), as
    in the backtest's `edgar.day_zero`. Companies often file the 8-K after
    the open even when the press release came out before it."""
    if filings.empty:
        return False
    f = earnings_filings(filings)
    if f.empty:
        return False
    t = pd.to_datetime(f["acceptanceDateTime"], utc=True).dt.tz_convert(NY)
    lo = pd.Timestamp(f"{prev_day.date()} 16:00", tz=NY)
    hi = pd.Timestamp(f"{day.date()} 16:00", tz=NY)
    return bool(((t >= lo) & (t < hi)).any())


def update_journal(
    journal: dict, day: str, shortlist: list, trades: list, breakout=None
) -> dict:
    """`journal` with `day` set (replacing any earlier entry) and equity
    recompounded over all days in date order."""
    days = dict(journal.get("days", {}))
    days[day] = {"shortlist": shortlist, "trades": trades}
    if breakout is not None:  # logged for comparison, never compounded
        days[day]["breakout_trades"] = breakout
    equity = START_EQUITY
    ordered = {}
    for d in sorted(days):
        entry = dict(days[d])
        entry["equity_before"] = equity
        equity += sum(float(t["pnl"]) for t in entry["trades"])
        entry["equity_after"] = equity
        ordered[d] = entry
    return {
        "start_equity": START_EQUITY,
        "equity": equity,
        "trades": sum(len(e["trades"]) for e in ordered.values()),
        "days": ordered,
    }


def _trade_line(t: dict) -> str:
    return (
        f"{t['ticker']} {t['direction']} {t['entry_time']} @ {t['entry']:.2f}, "
        f"stop {t['stop']:.2f} -> {t['exit_reason']} {t['exit_time']} @ "
        f"{t['exit']:.2f}: {t['r_multiple']:+.2f}R (${t['pnl']:+,.0f})"
    )


def format_day(day: str, entry: dict) -> str:
    lines = [f"Earnings gap-up forward test (paper, simulated) - {day}"]
    sl = entry["shortlist"]
    lines.append(
        "Shortlist: "
        + (
            ", ".join(
                f"{s['ticker']} +{s['pm_gap'] * 100:.1f}% " f"RVOL {s['pm_rvol']:.1f}x"
                for s in sl
            )
            if sl
            else "none"
        )
    )
    lines += [_trade_line(t) for t in entry["trades"]] or ["No trade."]
    lines.append(f"Journal equity: ${entry['equity_after']:,.0f}")
    return "\n".join(lines)


def weekly_summary(journal: dict, today: pd.Timestamp) -> str:
    trades = [t for e in journal.get("days", {}).values() for t in e["trades"]]
    week_start = (today - pd.Timedelta(days=today.weekday())).strftime("%Y-%m-%d")
    week_end = (pd.Timestamp(week_start) + pd.Timedelta(days=7)).strftime("%Y-%m-%d")
    week = [
        t
        for d, e in journal.get("days", {}).items()
        if week_start <= d < week_end
        for t in e["trades"]
    ]
    r = [float(t["r_multiple"]) for t in trades]
    exp = sum(r) / len(r) if r else 0.0
    wins = sum(x > 0 for x in r)
    return "\n".join(
        [
            f"Earnings gap-up forward test (paper) - week of {week_start}",
            f"This week: {len(week)} trades, "
            f"{sum(float(t['pnl']) for t in week):+,.0f} USD",
            f"So far: {len(trades)} trades of {TARGET_TRADES} needed, "
            f"win {wins}/{len(r)}, expectancy {exp:+.2f}R",
            f"Journal equity: ${journal.get('equity', START_EQUITY):,.0f} "
            f"(start ${START_EQUITY:,.0f})",
        ]
    )
