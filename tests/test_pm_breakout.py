"""Premarket high/low breakout (docs/specs/pm-breakout-spec.md, part A).

Synthetic bars only. Slippage 0 unless a test says so.
"""

from __future__ import annotations

import pandas as pd
import pytest

from backend.app.quant.intraday.pm_breakout import PMBParams, simulate_pm_breakout
from backend.app.quant.intraday.premarket import premarket_features

NY = "America/New_York"
DAY = "2024-03-04"
P0 = PMBParams(slippage=0.0)
PMH, PML = 102.0, 98.0


def session(base: float = 100.0) -> pd.DataFrame:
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


def put(df, hhmm, o, h, l, c):  # noqa: E741
    df.loc[pd.Timestamp(f"{DAY} {hhmm}", tz=NY), ["Open", "High", "Low", "Close"]] = [
        o,
        h,
        l,
        c,
    ]


def test_long_when_open_below_pm_high_then_breaks_it_within_15_min():
    df = session(101.0)
    put(df, "09:30", 101.0, 101.8, 100.0, 101.5)
    put(df, "09:35", 101.5, 102.4, 101.2, 102.3)  # breaks 102 -> fill 102
    put(df, "10:30", 102.3, 106.1, 102.2, 106.0)  # stop 100 (range low), 2R = 106
    r = simulate_pm_breakout(df, PMH, PML, P0)
    assert r["status"] == "traded" and r["direction"] == "long"
    assert r["entry"] == pytest.approx(102.0) and r["stop"] == 100.0
    assert r["exit_reason"] == "target" and r["r_multiple"] == pytest.approx(2.0)


def test_short_when_open_above_pm_low_then_breaks_it():
    df = session(99.0)
    put(df, "09:30", 99.0, 100.0, 98.5, 98.6)
    put(df, "09:40", 98.6, 98.7, 97.8, 97.9)  # breaks 98
    r = simulate_pm_breakout(df, PMH, PML, P0)
    assert r["direction"] == "short" and r["entry"] == pytest.approx(98.0)
    assert r["stop"] == 100.0  # highest high 09:30-09:40
    assert r["entry_time"] == pd.Timestamp(f"{DAY} 09:40", tz=NY)


def test_open_above_pm_high_never_goes_long():
    df = session(103.0)
    put(df, "09:30", 102.5, 103.5, 102.4, 103.0)
    assert simulate_pm_breakout(df, PMH, PML, P0)["status"] == "no_trigger"


def test_break_after_0945_is_ignored():
    df = session(101.0)
    put(df, "09:45", 101.0, 102.5, 100.9, 102.4)
    assert simulate_pm_breakout(df, PMH, PML, P0)["status"] == "no_trigger"


def test_first_break_wins_and_a_bar_breaking_both_is_skipped():
    df = session(100.0)
    put(df, "09:30", 100.0, 102.5, 97.5, 100.0)
    assert simulate_pm_breakout(df, PMH, PML, P0)["status"] == "both_levels"


def test_gap_through_fills_at_open():
    df = session(101.0)
    put(df, "09:30", 101.0, 101.5, 100.5, 101.4)
    put(df, "09:35", 102.3, 102.6, 102.2, 102.5)
    r = simulate_pm_breakout(df, PMH, PML, PMBParams(slippage=0.001))
    assert r["entry"] == pytest.approx(102.3 * 1.001)


def test_opposite_pm_level_stop_variant_and_risk_band():
    df = session(101.0)
    put(df, "09:30", 101.0, 101.8, 100.0, 101.5)
    put(df, "09:35", 101.5, 102.4, 101.2, 102.3)
    r = simulate_pm_breakout(df, PMH, PML, PMBParams(slippage=0.0, stop="pm_level"))
    assert r["status"] == "large_risk"  # 102 -> 98 is 3.9%
    r = simulate_pm_breakout(df, 102.0, 99.5, PMBParams(slippage=0.0, stop="pm_level"))
    assert r["stop"] == 99.5 and r["status"] == "traded"


def test_premarket_features_include_pm_high_and_low():
    days = pd.bdate_range("2024-01-02", periods=2)
    idx = pd.DatetimeIndex(
        pd.to_datetime([f"{days[1].date()} 08:00", f"{days[1].date()} 09:00"])
    ).tz_localize(NY)
    pm = pd.DataFrame(
        {
            "High": [11.0, 12.5],
            "Low": [9.5, 10.0],
            "Close": [10, 12],
            "Volume": [1.0, 1.0],
        },
        index=idx,
    )
    daily = pd.DataFrame({"Close": 10.0}, index=days)
    f = premarket_features(pm, daily, lookback=1, min_periods=1)
    assert f.loc[days[1], "pm_high"] == 12.5 and f.loc[days[1], "pm_low"] == 9.5


def test_range_stop_uses_bars_before_the_entry_bar():
    # The entry bar sets the session low and then breaks out. Its own low must
    # not be the stop, or the stop is "hit" on the fill bar every time.
    df = session(101.0)
    put(df, "09:30", 101.0, 101.8, 100.5, 101.5)
    put(df, "09:35", 101.5, 102.4, 100.0, 102.3)
    r = simulate_pm_breakout(df, PMH, PML, P0)
    assert r["stop"] == 100.5
    assert r["exit_reason"] == "stop"  # 09:35 low 100 <= 100.5: order unknown


def test_break_in_the_first_bar_has_no_range_yet():
    df = session(101.0)
    put(df, "09:30", 101.0, 102.4, 100.0, 102.3)
    assert simulate_pm_breakout(df, PMH, PML, P0)["status"] == "first_bar_break"


def test_inclusive_range_stop_is_the_optimistic_bound():
    # Spec reading "bars from 09:30 to the entry bar": the entry bar's own low
    # counts, and since its order is unknown the bar is not checked for exits.
    df = session(101.0)
    put(df, "09:30", 101.0, 101.8, 100.5, 101.5)
    put(df, "09:35", 101.5, 102.4, 100.0, 102.3)
    r = simulate_pm_breakout(df, PMH, PML, PMBParams(slippage=0.0, stop="range_incl"))
    assert r["stop"] == 100.0 and r["exit_reason"] == "eod"


def test_inclusive_range_allows_a_first_bar_break():
    df = session(101.0)
    put(df, "09:30", 101.0, 102.4, 100.0, 102.3)
    r = simulate_pm_breakout(df, PMH, PML, PMBParams(slippage=0.0, stop="range_incl"))
    assert r["status"] == "traded" and r["stop"] == 100.0


def test_premarket_levels_on_another_price_scale_are_flagged():
    df = session(101.0)  # e.g. a split between the two downloads
    r = simulate_pm_breakout(df, 204.0, 196.0, P0, pm_last=200.0)
    assert r["status"] == "data_mismatch"
