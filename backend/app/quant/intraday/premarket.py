"""Premarket bars (04:00-09:30 New York) and the features ranked on them.

`premarket_only` is the session filter `download_dates` uses to stage
premarket bars. `premarket_features` gives, per session of a ticker's daily
bars: premarket volume, last premarket close, gap from the prior regular
close and relative volume against the prior `lookback` sessions.
"""

from __future__ import annotations

from datetime import time

import pandas as pd

NY = "America/New_York"
PM_START = time(4, 0)
PM_END = time(9, 30)


def premarket_only(bars: pd.DataFrame) -> pd.DataFrame:
    """Bars starting 04:00 to before 09:30 New York; naive stamps are UTC."""
    idx = bars.index
    if idx.tz is None:
        idx = idx.tz_localize("UTC")
    out = bars.set_axis(idx.tz_convert(NY))
    t = out.index.time
    return out[(t >= PM_START) & (t < PM_END)].sort_index()


def premarket_features(
    pm_bars: pd.DataFrame,
    daily: pd.DataFrame,
    lookback: int = 20,
    min_periods: int = 15,
) -> pd.DataFrame:
    """Indexed like `daily` (naive session dates, with `Close`, from the same
    split-adjusted source as `pm_bars`): `pm_volume` (0 when no premarket
    bar), `pm_last`, `pm_high`, `pm_low`, `prev_close`, `pm_gap` = pm_last / prev_close - 1 and
    `pm_rvol` = pm_volume / mean pm_volume of the prior `lookback` sessions
    (NaN under `min_periods` sessions or a zero baseline)."""
    sessions = daily.index
    if len(pm_bars):
        idx = pm_bars.index
        if idx.tz is None:  # naive stamps are UTC, as in premarket_only
            idx = idx.tz_localize("UTC")
        day = idx.tz_convert(NY).tz_localize(None).normalize()
        vol = pm_bars["Volume"].groupby(day).sum()
        last = pm_bars["Close"].groupby(day).last()
        high = pm_bars["High"].groupby(day).max()
        low = pm_bars["Low"].groupby(day).min()
    else:
        vol = last = high = low = pd.Series(dtype=float)
    out = pd.DataFrame(index=sessions)
    out["pm_volume"] = vol.reindex(sessions, fill_value=0.0).astype(float)
    out["pm_last"] = last.reindex(sessions)
    out["pm_high"] = high.reindex(sessions)
    out["pm_low"] = low.reindex(sessions)
    out["prev_close"] = daily["Close"].shift(1)
    out["pm_gap"] = out["pm_last"] / out["prev_close"] - 1
    prior = out["pm_volume"].shift(1).rolling(lookback, min_periods=min_periods).mean()
    out["pm_rvol"] = out["pm_volume"] / prior.where(prior > 0)
    return out
