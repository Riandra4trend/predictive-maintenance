"""Batch ingestion over HTTP: store the readings, then process every window they completed.

After the readings are in the lake, each asset they touched is advanced from where its runtime stopped to the last
complete window, through the same processor the stream and the demo build use, and the results are written to the
warehouse. Readings older than what an asset has already processed are stored but do not reopen closed windows.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..config import PipelineConfig
from ..contracts import SITE_ASSET_ID, Reading
from ..features.grid import align_down, build_grid
from ..ingest.batch import IngestOutcome, ingest_batch
from ..storage.assets_repo import assets, plant_facts, save_plant
from ..storage.lake import ReadingLake
from ..storage.warehouse import Warehouse
from .paths import DataPaths
from .persist import persist
from .runtime import asset_lock, load_runtime, save_runtime

AS_OF = "as_of"


@dataclass(frozen=True)
class BatchProcessed:
    outcome: IngestOutcome
    windows: dict[str, int] = field(default_factory=dict)


def _advance(
    paths: DataPaths, warehouse: Warehouse, lake: ReadingLake, asset_id: str, latest: float, config: PipelineConfig
) -> tuple[int, float]:
    with asset_lock(asset_id):
        processor = load_runtime(paths, asset_id)
        start = processor.processed_until
        end = align_down(latest, config.window_seconds)
        if start is None or end <= start:
            return 0, start or 0.0
        grid = build_grid(lake.read_asset(asset_id, start, end), lake.read_ambient(start, end), start, end, config)
        results = processor.process(grid)
        persist(warehouse, processor, [results])
        save_runtime(paths, processor)
        return results.n, end


def ingest_and_process(
    paths: DataPaths, warehouse: Warehouse, lake: ReadingLake, readings: list[Reading], config: PipelineConfig
) -> BatchProcessed:
    known = {str(row["asset_id"]) for row in assets(warehouse)}
    outcome = ingest_batch(lake, readings, known)
    windows: dict[str, int] = {}
    furthest = 0.0
    for asset_id, latest in outcome.latest.items():
        if asset_id == SITE_ASSET_ID:
            continue
        count, end = _advance(paths, warehouse, lake, asset_id, latest, config)
        if count:
            windows[asset_id] = count
            furthest = max(furthest, end)
    current = float(plant_facts(warehouse).get(AS_OF, "0") or 0.0)
    if furthest > current:
        save_plant(warehouse, {AS_OF: str(furthest)})
    return BatchProcessed(outcome, windows)
