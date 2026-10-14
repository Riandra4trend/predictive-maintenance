"""Window results: one row per asset and 30-minute window, written in bulk and read back as columns."""

from __future__ import annotations

from typing import Any

import numpy as np

from ..processing.processor import WindowResults
from .warehouse import FEATURE_COLUMNS, SIGNAL_COLUMNS, Warehouse


def _timestamps(epoch_seconds: np.ndarray) -> np.ndarray:
    return np.asarray((epoch_seconds * 1000.0).round().astype("datetime64[ms]"))


def window_frame(results: WindowResults) -> dict[str, np.ndarray]:
    frame: dict[str, np.ndarray] = {
        "asset_id": np.full(results.n, results.asset_id),
        "window_start": _timestamps(results.starts),
        "model_version": np.full(results.n, results.model_version, dtype=np.int32),
        "regime": results.regime.astype(np.int32),
        "running_fraction": results.running_fraction,
        "scored": results.scored,
        "forest_index": results.forest_index,
        "pca_index": results.pca_index,
        "anomaly_index": results.anomaly_index,
        "explained_by": results.explained_by.astype(np.int8),
        "ambient": results.ambient,
        "temp_rise": results.temp_rise,
        "hi": results.hi,
    }
    for position, name in enumerate(SIGNAL_COLUMNS):
        frame[f"c_{name}"] = results.contributions[:, position]
        frame[f"s_{name}"] = results.status[:, position].astype(np.int8)
        frame[f"v_{name}"] = results.coverage[:, position]
        frame[f"m_{name}"] = results.means[:, position]
    for position, name in enumerate(FEATURE_COLUMNS):
        frame[name] = results.features[:, position]
    return frame


def save_windows(warehouse: Warehouse, results: WindowResults) -> None:
    if results.n:
        warehouse.insert_frame("windows", window_frame(results))


def windows_between(warehouse: Warehouse, asset_id: str, start_ms: int, end_ms: int) -> dict[str, np.ndarray]:
    return warehouse.columns(
        "SELECT epoch_ms(window_start) AS start_ms, * EXCLUDE (window_start) FROM windows "
        "WHERE asset_id = ? AND window_start >= make_timestamp(? * 1000) AND window_start < make_timestamp(? * 1000) "
        "ORDER BY window_start",
        [asset_id, start_ms, end_ms],
    )


def latest_windows(warehouse: Warehouse) -> list[dict[str, Any]]:
    return warehouse.rows(
        "SELECT epoch_ms(window_start) AS start_ms, * EXCLUDE (window_start) FROM windows "
        "QUALIFY row_number() OVER (PARTITION BY asset_id ORDER BY window_start DESC) = 1"
    )


def index_trend(warehouse: Warehouse, start_ms: int) -> dict[str, np.ndarray]:
    return warehouse.columns(
        "SELECT asset_id, epoch_ms(window_start) AS start_ms, anomaly_index, regime FROM windows "
        "WHERE window_start >= make_timestamp(? * 1000) ORDER BY asset_id, window_start",
        [start_ms],
    )


def baseline_features(warehouse: Warehouse, asset_id: str) -> dict[str, np.ndarray]:
    columns = ", ".join(FEATURE_COLUMNS)
    return warehouse.columns(
        f"SELECT epoch_ms(window_start) AS start_ms, regime, {columns} FROM windows "
        "WHERE asset_id = ? AND scored ORDER BY window_start",
        [asset_id],
    )


def running_share(warehouse: Warehouse, asset_id: str, start_ms: int) -> float:
    rows = warehouse.rows(
        "SELECT avg(coalesce(running_fraction, 0)) AS share FROM windows "
        "WHERE asset_id = ? AND window_start >= make_timestamp(? * 1000)",
        [asset_id, start_ms],
    )
    share = rows[0]["share"] if rows else None
    return float(share) if isinstance(share, float) else 0.0
