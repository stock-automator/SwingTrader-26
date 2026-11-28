"""Gap-up open-candle day trade (docs/specs/gap-open-candle-spec.md).

Synthetic bars only: no network, no `data/raw/`. Every fill below is worked
out by hand from the spec's rules. Slippage is 0 unless a test says so, so
the arithmetic stays readable.
"""

from __future__ import annotations

from datetime import time

import numpy as np
import pandas as pd
import pytest

from backend.app.quant.intraday.open_candle import (
    OCParams,
    ShortlistParams,
    member_on,
    run_oc_portfolio,
    shortlist,
    simulate_open_candle,
)

NY = "America/New_York"
DAY = "2024-03-04"
P0 = OCParams(slippage=0.0)


def session(base: float = 100.0) -> pd.DataFrame:
    """78 flat 5-minute bars (09:30 ... 15:55) at `base`, range +-0.05."""
    idx = pd.date_range(f"{DAY} 09:30", periods=78, freq="5min", tz=NY)
    return pd.DataFrame(
        {
            "Open": base,
            "High": base + 0.05,
            "Low": base - 0.05,
            "Close": base,
            "Volume": 1_000.0,
        },
        index=idx,
    )


def put(df, hhmm, o, h, l, c, v=None):  # noqa: E741
    ts = pd.Timestamp(f"{DAY} {hhmm}", tz=NY)
    df.loc[ts, ["Open", "High", "Low", "Close"]] = [o, h, l, c]
    if v is not None:
        df.loc[ts, "Volume"] = v


def green_day() -> pd.DataFrame:
    """First 5-min candle 100 -> 101, range 99-101.5; flat at 101 after."""
    df = session(101.0)
    put(df, "09:30", 100.0, 101.5, 99.0, 101.0)
    return df


# ------------------------------------------------------------ direction


def test_green_first_candle_goes_long_on_break_of_its_high_and_hits_2r():
    df = green_day()
    put(df, "09:45", 101.2, 101.8, 101.1, 101.7)  # breaks 101.5 -> fill 101.5
    put(df, "10:30", 101.7, 106.6, 101.6, 106.0)  # target 101.5 + 2*2.5 = 106.5
    r = simulate_open_candle(df, P0)
    assert r["status"] == "traded" and r["direction"] == "long"
    assert r["entry"] == pytest.approx(101.5) and r["stop"] == 99.0
    assert r["exit_reason"] == "target" and r["exit"] == pytest.approx(106.5)
    assert r["r_multiple"] == pytest.approx(2.0)
    assert r["entry_time"] == pd.Timestamp(f"{DAY} 09:45", tz=NY)


def test_red_first_candle_goes_short_on_break_of_its_low():
    df = session(99.0)
    put(df, "09:30", 100.0, 100.5, 98.5, 99.0)  # red, range 98.5-100.5
    put(df, "09:40", 98.9, 98.9, 98.0, 98.2)  # breaks 98.5
    put(df, "10:00", 98.2, 100.6, 98.1, 100.4)  # stop 100.5
    r = simulate_open_candle(df, P0)
    assert r["direction"] == "short" and r["entry"] == pytest.approx(98.5)
    assert r["exit_reason"] == "stop" and r["r_multiple"] == pytest.approx(-1.0)


def test_doji_first_candle_is_skipped():
    df = session()
    put(df, "09:30", 100.0, 101.0, 99.0, 100.05)  # body 0.05% < 0.1%
    assert simulate_open_candle(df, P0)["status"] == "doji"


# ------------------------------------------------------------ 15-minute candle


def test_15min_candle_aggregates_first_three_bars():
    df = session(101.0)
    put(df, "09:30", 100.0, 100.8, 99.5, 100.5)
    put(df, "09:35", 100.5, 101.6, 99.0, 101.2)
    put(df, "09:40", 101.2, 101.4, 100.9, 101.0)  # 15-min: O100 H101.6 L99 C101
    put(df, "09:45", 101.0, 101.7, 100.9, 101.5)  # first bar allowed to break
    r = simulate_open_candle(df, OCParams(slippage=0.0, candle_minutes=15))
    assert r["direction"] == "long" and r["stop"] == 99.0
    assert r["entry"] == pytest.approx(101.6)
    assert r["entry_time"] == pd.Timestamp(f"{DAY} 09:45", tz=NY)


def test_15min_candle_needs_its_three_bars():
    df = green_day().drop(pd.Timestamp(f"{DAY} 09:35", tz=NY))
    r = simulate_open_candle(df, OCParams(slippage=0.0, candle_minutes=15))
    assert r["status"] == "no_first_bar"


# ------------------------------------------------------------ entries


def test_close_entry_fills_at_next_bar_open():
    df = green_day()
    put(df, "09:35", 101.1, 101.2, 100.9, 101.0)
    r = simulate_open_candle(df, OCParams(slippage=0.0, entry="close"))
    assert r["entry"] == pytest.approx(101.1)
    assert r["entry_time"] == pd.Timestamp(f"{DAY} 09:35", tz=NY)


def test_break_through_gap_fills_at_bar_open_plus_slippage():
    df = green_day()
    put(df, "09:35", 101.8, 101.9, 101.7, 101.8)  # opens above 101.5
    r = simulate_open_candle(df, OCParams(slippage=0.001))
    assert r["entry"] == pytest.approx(101.8 * 1.001)
    # Flat afterwards: exits at the 15:55 close minus slippage.
    assert r["exit_reason"] == "eod" and r["exit"] == pytest.approx(101.0 * 0.999)


def test_no_break_before_1100_is_no_trigger():
    df = green_day()
    put(df, "11:00", 101.2, 102.0, 101.1, 101.9)
    assert simulate_open_candle(df, P0)["status"] == "no_trigger"


# ------------------------------------------------------------ risk bounds


def test_risk_under_02pct_or_over_3pct_is_skipped():
    tight = session()
    put(tight, "09:30", 99.95, 100.1, 99.95, 100.1)  # risk 0.15 on 100.1
    assert simulate_open_candle(tight, P0)["status"] == "small_risk"
    wide = session()
    put(wide, "09:30", 96.0, 100.0, 96.0, 99.5)  # risk 4 on 100 = 4%
    assert simulate_open_candle(wide, P0)["status"] == "large_risk"


def test_open_mismatch_with_daily_cache_is_flagged():
    r = simulate_open_candle(green_day(), P0, daily_open=110.0)
    assert r["status"] == "data_mismatch"


# ------------------------------------------------------------ exits


def test_3r_target():
    df = green_day()
    put(df, "09:45", 101.2, 101.8, 101.1, 101.7)
    put(df, "10:30", 101.7, 106.6, 101.6, 106.0)  # 2R only
    put(df, "11:00", 106.0, 109.1, 105.9, 109.0)  # 3R = 109.0
    r = simulate_open_candle(df, OCParams(slippage=0.0, target_r=3.0))
    assert r["exit_reason"] == "target" and r["r_multiple"] == pytest.approx(3.0)


def test_1130_time_stop_exits_at_the_1125_bar_close():
    df = green_day()
    put(df, "09:45", 101.2, 101.8, 101.1, 101.7)
    put(df, "11:25", 102.0, 102.6, 101.9, 102.5)
    r = simulate_open_candle(df, OCParams(slippage=0.0, exit_bar=time(11, 25)))
    assert r["exit_reason"] == "eod" and r["exit"] == pytest.approx(102.5)
    assert r["exit_time"] == pd.Timestamp(f"{DAY} 11:25", tz=NY)


def test_bar_touching_stop_and_target_counts_as_stop():
    df = green_day()
    put(df, "09:45", 101.2, 101.8, 101.1, 101.7)
    put(df, "10:00", 101.7, 107.0, 98.0, 101.0)
    assert simulate_open_candle(df, P0)["exit_reason"] == "stop"


# ------------------------------------------------------------ VWAP filter


def test_vwap_filter_blocks_long_when_prior_close_is_below_vwap():
    df = green_day()
    # A big-volume bar at 101.45 (no break) lifts VWAP above the 101.2 close
    # of the bar before the 09:45 break.
    put(df, "09:35", 101.45, 101.45, 101.45, 101.45, v=50_000)
    put(df, "09:40", 101.3, 101.4, 101.2, 101.2)
    put(df, "09:45", 101.2, 101.8, 101.1, 101.7)
    r = simulate_open_candle(df, OCParams(slippage=0.0, vwap_filter=True))
    assert r["status"] == "vwap_block"
    assert simulate_open_candle(df, P0)["status"] == "traded"


def test_vwap_filter_allows_long_above_vwap():
    df = green_day()
    put(df, "09:45", 101.2, 101.8, 101.1, 101.7)
    r = simulate_open_candle(df, OCParams(slippage=0.0, vwap_filter=True))
    assert r["status"] == "traded"


# ------------------------------------------------------------ shortlist


def cand(ticker, date=DAY, **kw):
    row = dict(
        date=pd.Timestamp(date),
        ticker=ticker,
        pm_gap=0.05,
        pm_last=50.0,
        pm_volume=200_000.0,
        pm_rvol=3.0,
        adv20=2e6,
        member=True,
        spy_gap=0.0,
    )
    row.update(kw)
    return row


def test_shortlist_filters_then_keeps_top5_by_rvol():
    rows = [cand(f"T{i}", pm_rvol=2.0 + i) for i in range(7)]
    rows += [
        cand("SMALLGAP", pm_gap=0.029, pm_rvol=99),
        cand("CHEAP", pm_last=4.9, pm_rvol=99),
        cand("THINPM", pm_volume=99_999, pm_rvol=99),
        cand("LOWRVOL", pm_rvol=1.99),
        cand("ILLIQ", adv20=999_999, pm_rvol=99),
        cand("NOTMEMBER", member=False, pm_rvol=99),
        cand("DOWN", pm_gap=-0.05, pm_rvol=99),
        cand("NORVOL", pm_rvol=np.nan),
    ]
    s = shortlist(pd.DataFrame(rows), ShortlistParams())
    assert list(s["ticker"]) == ["T6", "T5", "T4", "T3", "T2"]
    assert list(s["rank"]) == [1, 2, 3, 4, 5]


def test_shortlist_by_gap_relative_to_spy():
    rows = [cand("A", pm_gap=0.05, spy_gap=0.03), cand("B", pm_gap=0.04, spy_gap=0.0)]
    s = shortlist(pd.DataFrame(rows), ShortlistParams(rank_by="rel_gap"))
    assert list(s["ticker"]) == ["B", "A"]


def test_shortlist_is_per_day():
    rows = [cand(f"A{i}", date="2024-03-04") for i in range(6)]
    rows += [cand("B", date="2024-03-05")]
    s = shortlist(pd.DataFrame(rows), ShortlistParams())
    assert s.groupby("date").size().to_dict() == {
        pd.Timestamp("2024-03-04"): 5,
        pd.Timestamp("2024-03-05"): 1,
    }


# ------------------------------------------------------------ membership


def test_member_on_uses_last_snapshot_before_the_day():
    membership = pd.DataFrame(
        {
            "date": pd.to_datetime(["2024-01-31", "2024-02-29", "2024-02-29"]),
            "ticker": ["OLD", "NEW", "X"],
        }
    )
    days = pd.to_datetime(["2024-02-15", "2024-02-29", "2024-03-01", "2024-01-10"])
    got = member_on(
        pd.DataFrame({"ticker": ["OLD", "NEW", "NEW", "OLD"], "date": days}), membership
    )
    # 02-29 itself still uses the January snapshot: the new one is month-end.
    assert list(got) == [True, False, True, True]


# ------------------------------------------------------------ portfolio


def trade(
    ticker,
    entry_t,
    exit_t,
    direction="long",
    entry=100.0,
    stop=99.0,
    exit_=102.0,
    date=DAY,
    spy_gap=0.0,
):
    sign = 1 if direction == "long" else -1
    return dict(
        date=pd.Timestamp(date),
        ticker=ticker,
        direction=direction,
        status="traded",
        entry=entry,
        stop=stop,
        exit=exit_,
        spy_gap=spy_gap,
        entry_time=pd.Timestamp(f"{date} {entry_t}", tz=NY),
        exit_time=pd.Timestamp(f"{date} {exit_t}", tz=NY),
        r_multiple=sign * (exit_ - entry) / abs(entry - stop),
    )


def test_max_three_open_at_once_and_a_freed_slot_is_reused():
    rows = [
        trade("A", "09:35", "10:00"),
        trade("B", "09:40", "15:55"),
        trade("C", "09:45", "15:55"),
        trade("D", "09:50", "15:55"),  # 3 open -> skipped
        trade("E", "10:05", "15:55"),  # A closed at 10:00 -> taken
    ]
    res = run_oc_portfolio(pd.DataFrame(rows), pd.DatetimeIndex([DAY]))
    assert list(res.trades["ticker"]) == ["A", "B", "C", "E"]


def test_sizing_1pct_risk_25pct_cap_and_short_pnl():
    rows = [
        trade("WIDE", "09:35", "15:55", entry=100.0, stop=95.0, exit_=110.0),
        trade("SHORT", "09:40", "15:55", "short", entry=50.0, stop=51.0, exit_=48.0),
    ]
    res = run_oc_portfolio(pd.DataFrame(rows), pd.DatetimeIndex([DAY]))
    t = res.trades.set_index("ticker")
    assert t.loc["WIDE", "shares"] == 20  # $100 risk / $5
    assert t.loc["SHORT", "shares"] == 50  # 25% cap: 2500 / 50 (risk alone: 100)
    assert t.loc["SHORT", "pnl"] == pytest.approx(100.0)
    assert res.equity.iloc[-1] == pytest.approx(10_000 + 200 + 100)


def test_direction_and_market_filter():
    rows = [
        trade("L_WEAK", "09:35", "15:55", "long", spy_gap=-0.004),
        trade("L_OK", "09:36", "15:55", "long", spy_gap=-0.002),
        trade(
            "S_STRONG",
            "09:37",
            "15:55",
            "short",
            entry=100,
            stop=101,
            exit_=99,
            spy_gap=0.004,
        ),
    ]
    df = pd.DataFrame(rows)
    sessions = pd.DatetimeIndex([DAY])
    got = run_oc_portfolio(df, sessions, market_filter=True).trades["ticker"]
    assert list(got) == ["L_OK"]
    longs = run_oc_portfolio(df, sessions, directions=("long",)).trades["ticker"]
    assert list(longs) == ["L_WEAK", "L_OK"]


def test_exposure_is_time_weighted_notional_share():
    # 20 shares x $100 = 20% of equity, held 10:00-12:55 = 36 of 78 bars.
    rows = [trade("A", "10:00", "12:55", entry=100.0, stop=95.0, exit_=100.0)]
    res = run_oc_portfolio(pd.DataFrame(rows), pd.DatetimeIndex([DAY]))
    assert res.exposure.iloc[0] == pytest.approx(0.2 * 36 / 78)


def test_microsecond_index_from_parquet_is_accepted():
    # Bars read back from parquet carry a datetime64[us] index; the first-bar
    # check once compared index dtypes and rejected 70% of real days.
    df = green_day()
    df.index = df.index.as_unit("us")
    put(df, "09:45", 101.2, 101.8, 101.1, 101.7)
    assert simulate_open_candle(df, P0)["status"] == "traded"
    p15 = OCParams(slippage=0.0, candle_minutes=15)
    assert simulate_open_candle(df, p15)["status"] != "no_first_bar"


def test_exposure_matched_spy_uses_spy_open_to_close_not_the_overnight_gap():
    # Gap-up days are often market gap-up days; a day trade never holds the
    # overnight gap, so the benchmark must not either.
    from backend.app.quant.intraday.open_candle import exposure_matched_spy

    days = pd.DatetimeIndex(["2024-03-04", "2024-03-05"])
    spy = pd.DataFrame({"Open": [110.0, 100.0], "Close": [121.0, 100.0]}, index=days)
    curve = exposure_matched_spy(spy, pd.Series([0.5, 0.5], index=days), 10_000)
    assert curve.iloc[-1] == pytest.approx(10_000 * (1 + 0.1 * 0.5))


def test_close_entry_checks_risk_on_the_real_fill():
    df = green_day()  # candle close 101, stop 99
    put(df, "09:35", 99.1, 99.2, 99.05, 99.1)  # opens 0.1 above the stop
    r = simulate_open_candle(df, OCParams(slippage=0.0, entry="close"))
    assert r["status"] == "small_risk"


def test_close_entry_opening_past_the_stop_is_its_own_status():
    df = green_day()
    put(df, "09:35", 98.5, 98.6, 98.4, 98.5)
    r = simulate_open_candle(df, OCParams(slippage=0.0, entry="close"))
    assert r["status"] == "gap_past_stop"


def test_break_gap_through_beyond_3pct_risk_is_skipped():
    df = green_day()  # high 101.5, stop 99 (2.5% planned)
    put(df, "09:35", 103.0, 103.1, 102.9, 103.0)  # fill 103 -> risk 3.9%
    r = simulate_open_candle(df, P0)
    assert r["status"] == "large_risk"


def test_portfolio_accepts_setups_where_nothing_reached_a_direction():
    rows = [dict(date=pd.Timestamp(DAY), ticker="X", status="doji", spy_gap=0.0)]
    res = run_oc_portfolio(pd.DataFrame(rows), pd.DatetimeIndex([DAY]))
    assert res.trades.empty and res.equity.iloc[-1] == 10_000


def test_one_minute_bars_build_the_same_5_minute_candle():
    idx = pd.date_range(f"{DAY} 09:30", periods=390, freq="1min", tz=NY)
    df = pd.DataFrame(
        {"Open": 101.0, "High": 101.05, "Low": 100.95, "Close": 101.0, "Volume": 100.0},
        index=idx,
    )
    # 09:30-09:34 make a green candle 100 -> 101, high 101.5, low 99.
    for m, (o, h, l, c) in enumerate(
        [
            (100, 100.5, 99, 100.2),
            (100.2, 101.5, 100.1, 101),
            (101, 101.2, 100.8, 101),
            (101, 101.1, 100.9, 101),
            (101, 101.1, 100.9, 101.0),
        ]
    ):
        df.iloc[m, :4] = [o, h, l, c]
    df.loc[pd.Timestamp(f"{DAY} 09:47", tz=NY), ["Open", "High", "Low", "Close"]] = [
        101.2,
        101.8,
        101.1,
        101.7,
    ]
    r = simulate_open_candle(df, OCParams(slippage=0.0, bar_minutes=1))
    assert r["direction"] == "long" and r["stop"] == 99.0
    assert r["entry"] == pytest.approx(101.5)
    assert r["entry_time"] == pd.Timestamp(f"{DAY} 09:47", tz=NY)
