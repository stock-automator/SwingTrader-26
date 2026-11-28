"""Premarket high/low breakout (docs/specs/pm-breakout-spec.md, part A).

On a shortlisted day (same shortlist as `open_candle`): long when the stock
opens below its premarket high and a 5-minute bar starting 09:30-09:40
trades above it; short when it opens above its premarket low and such a bar
trades below it. The first break wins; a bar breaking both is skipped. Fill
at the level, or at the bar's open if it opens beyond it, plus slippage.
Stop: the opening range so far (low / high of the completed bars before the
entry bar; a break inside the first bar has no range yet and is skipped as
`first_bar_break`: the pessimistic bound), `range_incl` (through the entry
bar, whose exits are then not checked: the optimistic bound), or the
opposite premarket level. Premarket levels more than 10% from the 09:30 open
are treated as another price scale (`data_mismatch`). Risk
must be 0.2%-3% of the price. Exits as in `resolve_exit`.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import time
from typing import Any

import numpy as np
import pandas as pd

from .gap_and_go import resolve_exit


@dataclass(frozen=True)
class PMBParams:
    stop: str = "range"  # or "range_incl", "pm_level"
    target_r: float = 2.0
    exit_bar: time = time(15, 55)
    last_entry: time = time(9, 45)
    slippage: float = 0.0005
    min_risk_pct: float = 0.002
    max_risk_pct: float = 0.03
    max_open_mismatch: float = 0.03
    #: Premarket last vs the 09:30 open beyond this = bars on another scale.
    max_pm_mismatch: float = 0.10


def simulate_pm_breakout(
    day: pd.DataFrame,
    pm_high: float,
    pm_low: float,
    p: PMBParams,
    daily_open: float | None = None,
    pm_last: float | None = None,
) -> dict[str, Any]:
    """`status`: no_first_bar, no_premarket, data_mismatch, both_levels,
    no_trigger, first_bar_break, small_risk, large_risk or traded."""
    if day.empty or day.index[0].time() != time(9, 30):
        return {"status": "no_first_bar"}
    if not (np.isfinite(pm_high) and np.isfinite(pm_low)):
        return {"status": "no_premarket"}
    o = day["Open"].to_numpy(float)
    h = day["High"].to_numpy(float)
    lo = day["Low"].to_numpy(float)
    c = day["Close"].to_numpy(float)
    if (
        daily_open is not None
        and pd.notna(daily_open)
        and abs(o[0] / daily_open - 1) > p.max_open_mismatch
    ):
        return {"status": "data_mismatch"}
    if (
        pm_last is not None
        and pd.notna(pm_last)
        and abs(o[0] / pm_last - 1) > p.max_pm_mismatch
    ):
        return {"status": "data_mismatch"}
    long_ok, short_ok = o[0] < pm_high, o[0] > pm_low
    times = np.array([ts.time() for ts in day.index])
    j = direction = None
    for k in np.flatnonzero(times < p.last_entry):
        up = long_ok and h[k] > pm_high
        down = short_ok and lo[k] < pm_low
        if up and down:
            return {"status": "both_levels"}
        if up or down:
            j, direction = int(k), "long" if up else "short"
            break
    if j is None:
        return {"status": "no_trigger"}
    long = direction == "long"
    sign = 1.0 if long else -1.0
    if p.stop == "range":
        if j == 0:
            return {"direction": direction, "status": "first_bar_break"}
        stop = lo[:j].min() if long else h[:j].max()
    elif p.stop == "range_incl":
        stop = lo[: j + 1].min() if long else h[: j + 1].max()
    elif p.stop == "pm_level":
        stop = pm_low if long else pm_high
    else:
        raise ValueError(f"unknown stop {p.stop!r}")
    level = pm_high if long else pm_low
    raw = max(o[j], level) if long else min(o[j], level)
    entry = raw * (1 + sign * p.slippage)
    risk = sign * (entry - stop)
    res: dict[str, Any] = {"direction": direction, "stop": stop}
    if risk <= 0 or risk / entry < p.min_risk_pct:
        return {**res, "status": "small_risk"}
    if risk / entry > p.max_risk_pct:
        return {**res, "status": "large_risk"}
    target = entry + sign * p.target_r * risk
    # With the entry bar's own extreme as the stop, that bar's order is
    # unknown, so exits are checked from the next bar (optimistic bound).
    start = j + 1 if p.stop == "range_incl" and j + 1 < len(day) else j
    k, reason, px = resolve_exit(
        o, h, lo, c, times, start, stop, target, long, p.exit_bar
    )
    exit_px = px * (1 - sign * p.slippage)
    return {
        **res,
        "status": "traded",
        "entry_time": day.index[j],
        "entry": entry,
        "target": target,
        "exit_time": day.index[k],
        "exit": exit_px,
        "exit_reason": reason,
        "r_multiple": sign * (exit_px - entry) / risk,
    }
