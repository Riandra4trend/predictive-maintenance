"""Time series for charts: window scores and statuses from the warehouse, raw signals from the lake.

Raw readings are aggregated in DuckDB into buckets wide enough to keep each chart under ``MAX_POINTS`` points,
with the mean, minimum and maximum of every bucket, so a spike stays visible however far the chart zooms out.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from asset_health.contracts import AMBIENT_SIGNAL, SIGNALS, SITE_ASSET_ID
from asset_health.detection.regimes import regime_name
from asset_health.quality.status import status_name
from asset_health.storage.assets_repo import plant_facts
from asset_health.storage.lake import ReadingLake
from asset_health.storage.warehouse import Warehouse
from asset_health.storage.windows_repo import windows_between

from .common import as_of_ms, asset_row, numbers

MAX_POINTS = 600
HOUR_MS = 3_600_000


def window_series(warehouse: Warehouse, asset_id: str, hours: int) -> dict[str, Any]:
    asset_row(warehouse, asset_id)
    end = as_of_ms(plant_facts(warehouse))
    start = end - hours * HOUR_MS
    columns = windows_between(warehouse, asset_id, start, end)
    if not columns or columns["start_ms"].size == 0:
        return {"asset_id": asset_id, "from": start, "to": end, "start": []}
    return {
        "asset_id": asset_id,
        "from": start,
        "to": end,
        "start": [int(value) for value in columns["start_ms"]],
        "regime": [regime_name(int(value)) for value in columns["regime"]],
        "anomaly_index": numbers(columns["anomaly_index"]),
        "forest_index": numbers(columns["forest_index"]),
        "pca_index": numbers(columns["pca_index"]),
        "health_index": numbers(columns["hi"]),
        "running_fraction": numbers(columns["running_fraction"]),
        "contributions": {str(s): numbers(columns[f"c_{s}"]) for s in SIGNALS},
        "status": {str(s): [str(status_name(int(code))) for code in columns[f"s_{s}"]] for s in SIGNALS},
    }


def _bucket_seconds(hours: int) -> int:
    return max(60, math.ceil(hours * 3600 / MAX_POINTS / 60) * 60)


def _bucketed(lake: ReadingLake, asset_id: str, signal: str, start: float, end: float, width: int) -> dict[str, Any]:
    rows = lake.bucketed(asset_id, signal, start, end, width)
    if not rows:
        return {"t": [], "mean": [], "low": [], "high": []}
    return {
        "t": [int(value * 1000) for value in np.asarray(rows["bucket"], dtype=np.float64)],
        "mean": numbers(rows["mean"]),
        "low": numbers(rows["low"]),
        "high": numbers(rows["high"]),
    }


def signal_series(warehouse: Warehouse, lake: ReadingLake, asset_id: str, hours: int) -> dict[str, Any]:
    row = asset_row(warehouse, asset_id)
    end = as_of_ms(plant_facts(warehouse)) / 1000.0
    start = end - hours * 3600
    width = _bucket_seconds(hours)
    units = {signal: details["unit"] for signal, details in row["profile"]["signals"].items()}
    return {
        "asset_id": asset_id,
        "from": int(start * 1000),
        "to": int(end * 1000),
        "bucket_seconds": width,
        "units": units,
        "signals": {str(s): _bucketed(lake, asset_id, str(s), start, end, width) for s in SIGNALS},
        "ambient": _bucketed(lake, SITE_ASSET_ID, AMBIENT_SIGNAL, start, end, width),
    }
