"""Batch ingestion: validated readings into the lake, with what was accepted, duplicated or unknown.

Readings for assets that are not in the register are counted and dropped rather than stored, so a mistyped tag
cannot start a phantom asset. Duplicates inside one batch keep the last copy; duplicates across batches are left
to the lake, which keeps the latest ingestion on read.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from ..contracts import SITE_ASSET_ID, Reading
from ..storage.lake import ReadingBatch, ReadingLake


@dataclass(frozen=True)
class IngestOutcome:
    received: int
    accepted: int
    duplicates: int
    unknown_assets: int
    days: list[str] = field(default_factory=list)
    latest: dict[str, float] = field(default_factory=dict)


def to_batch(readings: list[Reading], known_assets: set[str]) -> tuple[ReadingBatch, int, int]:
    """Columnar batch of known, de-duplicated readings, with the duplicate and unknown-asset counts."""
    allowed = known_assets | {SITE_ASSET_ID}
    latest: dict[tuple[str, str, int], Reading] = {}
    unknown = 0
    for reading in readings:
        if reading.asset_id not in allowed:
            unknown += 1
            continue
        latest[(reading.asset_id, reading.signal, round(reading.ts.timestamp() * 1000))] = reading
    kept = list(latest.values())
    duplicates = len(readings) - unknown - len(kept)
    batch = ReadingBatch(
        asset_id=np.array([r.asset_id for r in kept], dtype=object),
        signal=np.array([r.signal for r in kept], dtype=object),
        ts=np.array([r.ts.timestamp() for r in kept], dtype=np.float64),
        value=np.array([r.value for r in kept], dtype=np.float64),
        quality=np.array([r.quality for r in kept], dtype=np.int8),
    )
    return batch, duplicates, unknown


def ingest_batch(lake: ReadingLake, readings: list[Reading], known_assets: set[str]) -> IngestOutcome:
    batch, duplicates, unknown = to_batch(readings, known_assets)
    days = lake.append(batch)
    latest: dict[str, float] = {}
    for asset_id, ts in zip(batch.asset_id, batch.ts, strict=True):
        latest[str(asset_id)] = max(latest.get(str(asset_id), float("-inf")), float(ts))
    return IngestOutcome(len(readings), batch.size, duplicates, unknown, days, latest)
