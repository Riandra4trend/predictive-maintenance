"""Raw readings in a Parquet lake, partitioned by UTC day, written and read through DuckDB.

Layout: ``<root>/day=YYYY-MM-DD/part_<uuid>.parquet``. Every ingested batch appends new files to the day
partitions it touches, so ingestion never rewrites history and a crash cannot corrupt what is already stored.
Reads name the days they need, so DuckDB opens only those partitions, and duplicates (an at-least-once delivery,
a re-sent batch) are dropped on read by keeping the latest ingestion of each (asset, signal, timestamp).

Text columns reach DuckDB as fixed-width unicode arrays, never as object arrays: DuckDB inspects an object column
value by value, which made one asset's 47-day backfill take about 15 s on the development laptop instead of under
a second.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import duckdb
import numpy as np

from ..arrays import FloatArray, Int8Array, unmask
from ..contracts import AMBIENT_SIGNAL, SIGNALS, SITE_ASSET_ID, Signal
from ..features.grid import SignalSamples

DAY_SECONDS = 86400.0


@dataclass(frozen=True)
class ReadingBatch:
    """Columnar readings: one entry per sample, timestamps in UTC epoch seconds."""

    asset_id: np.ndarray
    signal: np.ndarray
    ts: FloatArray
    value: FloatArray
    quality: Int8Array

    @property
    def size(self) -> int:
        return int(self.ts.shape[0])

    @classmethod
    def from_samples[K: str](cls, asset_id: str, samples: Mapping[K, SignalSamples]) -> ReadingBatch:
        parts = [(signal, s) for signal, s in samples.items() if s.ts.size]
        if not parts:
            return cls.empty()
        return cls(
            asset_id=np.full(sum(s.ts.size for _, s in parts), asset_id, dtype=object),
            signal=np.concatenate([np.full(s.ts.size, str(signal), dtype=object) for signal, s in parts]),
            ts=np.concatenate([s.ts for _, s in parts]),
            value=np.concatenate([s.value for _, s in parts]),
            quality=np.concatenate([s.quality for _, s in parts]).astype(np.int8),
        )

    @classmethod
    def empty(cls) -> ReadingBatch:
        return cls(
            np.empty(0, dtype=object), np.empty(0, dtype=object), np.empty(0), np.empty(0), np.empty(0, dtype=np.int8)
        )


def day_name(epoch_seconds: float) -> str:
    return datetime.fromtimestamp(epoch_seconds, tz=UTC).strftime("%Y-%m-%d")


def _as_utc(epoch_seconds: float) -> datetime:
    return datetime.fromtimestamp(epoch_seconds, tz=UTC).replace(tzinfo=None)


class ReadingLake:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    @property
    def _glob(self) -> str:
        return f"{self.root.as_posix()}/day=*/*.parquet"

    def days(self) -> list[str]:
        return sorted(path.name.removeprefix("day=") for path in self.root.glob("day=*") if any(path.iterdir()))

    def append(self, batch: ReadingBatch) -> list[str]:
        """Write one batch; returns the UTC days it touched."""
        if batch.size == 0:
            return []
        frame = {
            "asset_id": batch.asset_id.astype(str),
            "signal": batch.signal.astype(str),
            "ts": (batch.ts * 1000.0).round().astype("datetime64[ms]"),
            "value": batch.value.astype(np.float64),
            "quality": batch.quality.astype(np.int8),
            "ingest_seq": np.full(batch.size, time.time_ns(), dtype=np.int64),
        }
        target = self.root.as_posix()
        with self._lock, duckdb.connect() as connection:
            connection.register("batch", frame)
            connection.execute(
                "COPY (SELECT asset_id, signal, CAST(ts AS TIMESTAMP) AS ts, CAST(value AS FLOAT) AS value, "
                "quality, ingest_seq, strftime(CAST(ts AS TIMESTAMP), '%Y-%m-%d') AS day FROM batch) "
                f"TO '{target}' (FORMAT PARQUET, PARTITION_BY (day), FILENAME_PATTERN 'part_{{uuid}}', APPEND true)"
            )
        return [day_name(float(day)) for day in np.unique(np.floor(batch.ts / DAY_SECONDS)) * DAY_SECONDS]

    def _select(
        self, where: str, parameters: list[object], start: float, end: float, columns: str
    ) -> dict[str, np.ndarray]:
        if not self.days():
            return {}
        first, last = day_name(start), day_name(end - 1e-3)
        query = (
            f"SELECT {columns} FROM read_parquet('{self._glob}', hive_partitioning = true) "
            f"WHERE day BETWEEN '{first}' AND '{last}' AND ts >= ? AND ts < ? AND {where} "
            "QUALIFY row_number() OVER (PARTITION BY asset_id, signal, ts ORDER BY ingest_seq DESC) = 1 "
            "ORDER BY ts"
        )
        with duckdb.connect() as connection:
            return unmask(connection.execute(query, [_as_utc(start), _as_utc(end), *parameters]).fetchnumpy())

    @staticmethod
    def _samples(rows: dict[str, np.ndarray], signal: str) -> SignalSamples:
        if not rows:
            return SignalSamples.empty()
        chosen = rows["signal"] == signal
        return SignalSamples(
            ts=np.asarray(rows["epoch_ms"][chosen], dtype=np.float64) / 1000.0,
            value=np.asarray(rows["value"][chosen], dtype=np.float64),
            quality=np.asarray(rows["quality"][chosen], dtype=np.int8),
        )

    def read_asset(self, asset_id: str, start: float, end: float) -> dict[Signal, SignalSamples]:
        rows = self._select("asset_id = ?", [asset_id], start, end, "signal, epoch_ms(ts) AS epoch_ms, value, quality")
        return {signal: self._samples(rows, str(signal)) for signal in SIGNALS}

    def read_ambient(self, start: float, end: float) -> SignalSamples:
        rows = self._select(
            "asset_id = ? AND signal = ?",
            [SITE_ASSET_ID, AMBIENT_SIGNAL],
            start,
            end,
            "signal, epoch_ms(ts) AS epoch_ms, value, quality",
        )
        return self._samples(rows, AMBIENT_SIGNAL)

    def bucketed(
        self, asset_id: str, signal: str, start: float, end: float, bucket_seconds: int
    ) -> dict[str, np.ndarray]:
        """Mean, minimum and maximum per time bucket, for charts."""
        if not self.days():
            return {}
        first, last = day_name(start), day_name(end - 1e-3)
        query = (
            "SELECT floor(epoch(ts) / ?) * ? AS bucket, avg(value) AS mean, min(value) AS low, max(value) AS high "
            f"FROM (SELECT ts, value FROM read_parquet('{self._glob}', hive_partitioning = true) "
            f"WHERE day BETWEEN '{first}' AND '{last}' AND ts >= ? AND ts < ? AND asset_id = ? AND signal = ? "
            "QUALIFY row_number() OVER (PARTITION BY ts ORDER BY ingest_seq DESC) = 1) "
            "GROUP BY bucket ORDER BY bucket"
        )
        with duckdb.connect() as connection:
            return unmask(
                connection.execute(
                    query, [bucket_seconds, bucket_seconds, _as_utc(start), _as_utc(end), asset_id, signal]
                ).fetchnumpy()
            )
