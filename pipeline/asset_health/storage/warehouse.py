"""The DuckDB warehouse: windows, alerts, remaining-life estimates, asset models and reports.

One process owns the database file. Requests arrive on several threads, so every statement runs under one lock
on one connection; the workload is small reads and occasional writes, which this serves comfortably. Timestamps
are stored as UTC and read back as epoch milliseconds, and structured payloads are stored as JSON text.
"""

from __future__ import annotations

import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import duckdb
import numpy as np

from ..arrays import unmask
from ..contracts import SIGNALS
from ..features.extract import FEATURES

SIGNAL_COLUMNS = [str(signal) for signal in SIGNALS]
FEATURE_COLUMNS = [f"f_{name.replace('.', '_')}" for name in FEATURES]
WINDOW_COLUMNS = [
    "asset_id VARCHAR",
    "window_start TIMESTAMP",
    "model_version INTEGER",
    "regime INTEGER",
    "running_fraction DOUBLE",
    "scored BOOLEAN",
    "forest_index DOUBLE",
    "pca_index DOUBLE",
    "anomaly_index DOUBLE",
    "explained_by TINYINT",
    "ambient DOUBLE",
    "temp_rise DOUBLE",
    "hi DOUBLE",
    *[f"c_{name} DOUBLE" for name in SIGNAL_COLUMNS],
    *[f"s_{name} TINYINT" for name in SIGNAL_COLUMNS],
    *[f"v_{name} DOUBLE" for name in SIGNAL_COLUMNS],
    *[f"m_{name} DOUBLE" for name in SIGNAL_COLUMNS],
    *[f"{name} DOUBLE" for name in FEATURE_COLUMNS],
]
SCHEMA = [
    "CREATE TABLE IF NOT EXISTS plant (key VARCHAR PRIMARY KEY, value VARCHAR)",
    "CREATE TABLE IF NOT EXISTS assets (asset_id VARCHAR PRIMARY KEY, name VARCHAR, area VARCHAR, "
    "asset_type VARCHAR, position INTEGER, profile VARCHAR, model_version INTEGER, model VARCHAR)",
    f"CREATE TABLE IF NOT EXISTS windows ({', '.join(WINDOW_COLUMNS)}, PRIMARY KEY (asset_id, window_start))",
    "CREATE TABLE IF NOT EXISTS alerts (alert_id VARCHAR PRIMARY KEY, asset_id VARCHAR, kind VARCHAR, route VARCHAR, "
    "severity VARCHAR, condition VARCHAR, workflow VARCHAR, signal VARCHAR, sensor_status VARCHAR, "
    "opened_at TIMESTAMP, last_active_at TIMESTAMP, cleared_at TIMESTAMP, acknowledged_at TIMESTAMP, "
    "acknowledged_by VARCHAR, resolved_at TIMESTAMP, resolved_by VARCHAR, verdict VARCHAR, finding VARCHAR, "
    "note VARCHAR, peak_index DOUBLE, window_count INTEGER, regime_at_open INTEGER, contributions VARCHAR, "
    "model_version INTEGER, rul_p10_hours DOUBLE)",
    "CREATE TABLE IF NOT EXISTS alert_events (alert_id VARCHAR, occurred_at TIMESTAMP, event VARCHAR, "
    "severity VARCHAR, detail VARCHAR)",
    "CREATE TABLE IF NOT EXISTS rul (asset_id VARCHAR PRIMARY KEY, as_of TIMESTAMP, status VARCHAR, payload VARCHAR)",
    "CREATE TABLE IF NOT EXISTS rul_history (asset_id VARCHAR, as_of TIMESTAMP, status VARCHAR, p10 DOUBLE, "
    "p50 DOUBLE, p90 DOUBLE, hi_now DOUBLE)",
    "CREATE TABLE IF NOT EXISTS reports (name VARCHAR PRIMARY KEY, payload VARCHAR)",
]


class Warehouse:
    def __init__(self, path: Path, read_only: bool = False) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self._connection = duckdb.connect(str(path), read_only=read_only)
        self._lock = threading.RLock()
        if not read_only:
            for statement in SCHEMA:
                self._connection.execute(statement)

    @contextmanager
    def session(self) -> Iterator[duckdb.DuckDBPyConnection]:
        with self._lock:
            yield self._connection

    def execute(self, sql: str, parameters: list[Any] | None = None) -> None:
        with self.session() as connection:
            connection.execute(sql, parameters or [])

    def rows(self, sql: str, parameters: list[Any] | None = None) -> list[dict[str, Any]]:
        with self.session() as connection:
            cursor = connection.execute(sql, parameters or [])
            names = [column[0] for column in cursor.description or []]
            return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]

    def columns(self, sql: str, parameters: list[Any] | None = None) -> dict[str, np.ndarray]:
        with self.session() as connection:
            return unmask(connection.execute(sql, parameters or []).fetchnumpy())

    def insert_frame(self, table: str, frame: dict[str, np.ndarray], replace: bool = True) -> None:
        verb = "INSERT OR REPLACE" if replace else "INSERT"
        with self.session() as connection:
            connection.register("frame", frame)
            try:
                connection.execute(f"{verb} INTO {table} BY NAME SELECT * FROM frame")
            finally:
                connection.unregister("frame")

    def close(self) -> None:
        with self._lock:
            self._connection.close()
