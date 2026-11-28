"""Data catalogue: stats are read from the files on disk (tmp_path only)."""

from __future__ import annotations

import pandas as pd

from backend.app.data.catalog import Dataset, dataset_stats, render_catalog


def write(path, start, periods, freq="D", tz=None):
    idx = pd.date_range(start, periods=periods, freq=freq, tz=tz)
    pd.DataFrame({"Close": range(periods)}, index=idx).to_parquet(path)


def test_stats_cover_every_ticker_file_and_skip_underscore_files(tmp_path):
    write(tmp_path / "AAA.parquet", "2020-01-01", 3)
    write(
        tmp_path / "BBB.parquet", "2019-06-01", 2, freq="30min", tz="America/New_York"
    )
    write(tmp_path / "_status.parquet", "2000-01-01", 1)
    s = dataset_stats(tmp_path)
    assert s["files"] == 2 and s["rows"] == 5
    assert s["first"] == "2019-06-01" and s["last"] == "2020-01-03"
    assert s["size_mb"] > 0


def test_single_file_dataset_and_missing_path(tmp_path):
    f = tmp_path / "events.parquet"
    pd.DataFrame({"day0": pd.to_datetime(["2021-01-04", "2022-02-01"])}).to_parquet(f)
    s = dataset_stats(f, date_column="day0")
    assert s["files"] == 1 and s["rows"] == 2 and s["last"] == "2022-02-01"
    assert dataset_stats(tmp_path / "nope")["files"] == 0


def test_render_lists_each_dataset_with_its_stats(tmp_path):
    write(tmp_path / "AAA.parquet", "2020-01-01", 3)
    ds = Dataset(
        "demo",
        tmp_path,
        "Daily bars",
        "Yahoo",
        "1 day",
        "regular",
        "split",
        "scripts/x.py",
        "none",
    )
    md = render_catalog([(ds, dataset_stats(tmp_path))], generated="2026-11-28")
    assert "| demo |" in md and "2020-01-01" in md and "scripts/x.py" in md
    assert "Generated 2026-11-28" in md


def test_dataset_glob_limits_files(tmp_path):
    write(tmp_path / "spy_30min_2020.parquet", "2020-01-01", 3)
    write(tmp_path / "calendar.parquet", "2010-01-01", 9)
    s = dataset_stats(tmp_path, pattern="spy_30min_*.parquet")
    assert s["files"] == 1 and s["rows"] == 3
