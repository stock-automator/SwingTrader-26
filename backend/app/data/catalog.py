"""Data catalogue: what is cached locally, so strategies reuse it.

`dataset_stats` reads only the index (or one date column) of each parquet
file, so the catalogue is always built from what is on disk, never typed by
hand. Files whose name starts with `_` (status, staging) are skipped.
`scripts/data_catalog.py` writes the result to `docs/data-catalog.md`.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd


@dataclass(frozen=True)
class Dataset:
    name: str
    path: Path
    what: str
    source: str
    bar: str
    session: str
    adjustment: str
    made_by: str
    limits: str
    date_column: str | None = None
    pattern: str = "*.parquet"


def _dates(f: Path, date_column: str | None) -> pd.Series | pd.Index:
    if f.suffix == ".csv":
        return pd.to_datetime(pd.read_csv(f, usecols=[date_column])[date_column])
    if date_column:
        return pd.to_datetime(pd.read_parquet(f, columns=[date_column])[date_column])
    return pd.read_parquet(f, columns=[]).index


def dataset_stats(
    path: Path, date_column: str | None = None, pattern: str = "*.parquet"
) -> dict:
    if path.is_dir():
        files = sorted(f for f in path.glob(pattern) if not f.name.startswith("_"))
    elif path.exists():
        files = [path]
    else:
        files = []
    rows, first, last = 0, None, None
    for f in files:
        idx = _dates(f, date_column)
        rows += len(idx)
        if not len(idx):
            continue
        lo, hi = idx.min(), idx.max()
        lo = lo.tz_localize(None) if getattr(lo, "tzinfo", None) else lo
        hi = hi.tz_localize(None) if getattr(hi, "tzinfo", None) else hi
        first = lo if first is None or lo < first else first
        last = hi if last is None or hi > last else last
    size = sum(f.stat().st_size for f in files) / 1e6
    return {
        "files": len(files),
        "rows": rows,
        "first": first.date().isoformat() if first is not None else "",
        "last": last.date().isoformat() if last is not None else "",
        "size_mb": size,
    }


def render_catalog(items: list[tuple[Dataset, dict]], generated: str) -> str:
    lines = [
        "# Data catalogue",
        "",
        f"Generated {generated} by `scripts/data_catalog.py` from the files on disk.",
        "Check here before downloading anything: reuse what exists, fetch only",
        "what is missing, and rerun the script after any download.",
        "",
        "| Dataset | What | Source | Bar | Session | Adjustment | Files | Rows "
        "| From | To | MB | Path | Made by |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for d, s in items:
        lines.append(
            f"| {d.name} | {d.what} | {d.source} | {d.bar} | {d.session} | "
            f"{d.adjustment} | {s['files']} | {s['rows']:,} | {s['first']} | "
            f"{s['last']} | {s['size_mb']:.1f} | `{d.path}` | `{d.made_by}` |"
        )
    lines += ["", "## Known limits", ""]
    lines += [f"- **{d.name}**: {d.limits}" for d, _ in items]
    return "\n".join(lines) + "\n"
