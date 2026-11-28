"""Premarket bars: session filter, download staging, features.

Synthetic data only: no network, no `data/raw/`, files go to `tmp_path`.
"""

from __future__ import annotations

import datetime as dt

import pandas as pd
import pytest

from backend.app.quant.intraday.downloader import consolidate, download_dates
from backend.app.quant.intraday.premarket import premarket_features, premarket_only

NY = "America/New_York"


def test_premarket_only_keeps_0400_to_before_0930_ny():
    # 08:30 UTC = 03:30 NY (dropped), 09:00 UTC = 04:00, 14:00 UTC = 09:00,
    # 14:30 UTC = 09:30 (regular, dropped).
    idx = pd.to_datetime(
        [
            "2024-01-02 08:30",
            "2024-01-02 09:00",
            "2024-01-02 14:00",
            "2024-01-02 14:30",
        ],
        utc=True,
    )
    df = pd.DataFrame({"Volume": [1, 2, 3, 4]}, index=idx)
    out = premarket_only(df)
    assert list(out["Volume"]) == [2, 3]
    assert str(out.index.tz) == NY


def test_download_dates_can_stage_premarket_bars(tmp_path):
    def fetch(symbols, day):
        ts = pd.to_datetime(
            [f"{day} 13:00", f"{day} 15:00"], utc=True
        )  # 08:00, 10:00 NY
        return pd.DataFrame(
            {
                "symbol": [symbols[0]] * 2,
                "timestamp": ts,
                "open": 1.0,
                "high": 1.0,
                "low": 1.0,
                "close": 1.0,
                "volume": [7.0, 9.0],
            }
        )

    staging, out = tmp_path / "s", tmp_path / "o"
    stats = download_dates(
        fetch, {dt.date(2024, 1, 2): ["A"]}, staging, session=premarket_only
    )
    assert stats["fetched"] == 1
    consolidate(staging, out)
    a = pd.read_parquet(out / "A.parquet")
    assert list(a["Volume"]) == [7.0] and a.index[0].hour == 8


def pm_bars(day: str, volumes=(100, 200), last=11.0) -> pd.DataFrame:
    idx = pd.DatetimeIndex(
        pd.to_datetime([f"{day} 08:30", f"{day} 09:00"])
    ).tz_localize(NY)
    return pd.DataFrame(
        {
            "Open": 10.0,
            "High": 11.0,
            "Low": 9.0,
            "Close": [10.5, last],
            "Volume": list(volumes),
        },
        index=idx,
    ).astype(float)


def daily(days, close=10.0) -> pd.DataFrame:
    return pd.DataFrame({"Close": close, "Volume": 1e6}, index=pd.DatetimeIndex(days))


def test_premarket_features_use_only_prior_sessions():
    days = pd.bdate_range("2024-01-02", periods=22)
    frames = [pm_bars(str(d.date())) for d in days[:-1]]
    frames.append(pm_bars(str(days[-1].date()), volumes=(600, 1200), last=12.0))
    f = premarket_features(pd.concat(frames), daily(days), lookback=20, min_periods=15)
    last = f.loc[days[-1]]
    assert last["pm_volume"] == 1800
    assert last["pm_rvol"] == pytest.approx(6.0)
    assert last["prev_close"] == 10.0 and last["pm_last"] == 12.0
    assert last["pm_gap"] == pytest.approx(0.2)
    assert pd.isna(f.loc[days[10], "pm_rvol"])  # under 15 prior sessions


def test_session_without_premarket_bars_counts_zero_volume():
    days = pd.bdate_range("2024-01-02", periods=3)
    pm = pd.concat([pm_bars(str(days[0].date())), pm_bars(str(days[2].date()))])
    f = premarket_features(pm, daily(days), lookback=1, min_periods=1)
    assert f.loc[days[1], "pm_volume"] == 0 and pd.isna(f.loc[days[1], "pm_last"])
    # Day 3's baseline is day 2's zero volume -> no RVOL rather than infinity.
    assert pd.isna(f.loc[days[2], "pm_rvol"])


def test_naive_premarket_stamps_are_utc():
    # 00:30 UTC on 01-03 is 19:30 NY on 01-02: not a 01-03 premarket bar.
    days = pd.bdate_range("2024-01-02", periods=2)
    idx = pd.to_datetime(["2024-01-03 00:30", "2024-01-03 13:00"])
    pm = pd.DataFrame(
        {"High": 2.0, "Low": 1.0, "Close": [1.0, 2.0], "Volume": [5.0, 7.0]}, index=idx
    )
    f = premarket_features(pm, daily(days), lookback=1, min_periods=1)
    assert f.loc[days[1], "pm_volume"] == 12.0 - 5.0
