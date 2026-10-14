"""Build the demo plant end to end: simulate, ingest, train, process, stream the last day, record feedback.

History is backfilled through the batch path into the lake, each asset is trained on readings read back from the
lake, and the final hours arrive as telemetry through the asyncio streaming consumer, out of order and with
duplicates, as a gateway would deliver them. Everything the dashboard shows is produced here, from synthetic data.
"""

from __future__ import annotations

import asyncio
import json
import logging
import shutil
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from plant_sim.plant import PlantSimulation, SignalSeries
from plant_sim.scenario import DEMO_DAYS, Scenario, demo_scenario
from plant_sim.telemetry import ambient_telemetry, asset_telemetry, merge_arrivals

from ..config import PipelineConfig
from ..contracts import AMBIENT_SIGNAL, SITE_ASSET_ID
from ..features.grid import WindowGrid, align_down, build_grid
from ..ingest.stream import InMemoryBroker, Message, StreamConsumer, StreamStats
from ..processing.processor import AssetProcessor, WindowResults
from ..processing.training import train
from ..service.paths import REPORT_PATH, DataPaths
from ..service.persist import persist
from ..service.runtime import save_runtime
from ..storage.assets_repo import EVALUATION_REPORT, save_asset, save_plant, save_report
from ..storage.lake import ReadingBatch, ReadingLake
from ..storage.warehouse import Warehouse
from ..version import app_version
from .feedback import apply_feedback
from .plant_adapter import TruthEpisode, asset_profile, series_samples, truth

log = logging.getLogger("asset_health.build")
STREAM_HOURS = 24.0


@dataclass(frozen=True)
class BuildSummary:
    assets: int
    alerts: int
    feedback_actions: int
    stream: StreamStats
    seconds: float
    as_of: float


class ProcessorSink:
    def __init__(self, processors: dict[str, AssetProcessor]) -> None:
        self.processors = processors
        self.results: dict[str, list[WindowResults]] = {asset_id: [] for asset_id in processors}

    def on_window(self, asset_id: str, grid: WindowGrid) -> None:
        self.results[asset_id].append(self.processors[asset_id].process(grid))


def _before(series: SignalSeries, cutoff: float, sample_seconds: int) -> SignalSeries:
    """Samples whose nominal slot is before the cutoff; the rest arrive through the stream."""
    keep = np.round(series.ts / sample_seconds) * sample_seconds < cutoff
    return SignalSeries(series.ts[keep], series.value[keep], series.quality[keep])


def _reset(paths: DataPaths) -> None:
    for target in (paths.lake.parent, paths.runtime):
        shutil.rmtree(target, ignore_errors=True)
    paths.warehouse.unlink(missing_ok=True)


def build_demo(
    paths: DataPaths,
    config: PipelineConfig,
    scenario: Scenario | None = None,
    stream_hours: float = STREAM_HOURS,
    report_path: Path | None = REPORT_PATH,
) -> BuildSummary:
    started = time.perf_counter()
    _reset(paths)
    scenario = scenario or demo_scenario(DEMO_DAYS)
    simulation = PlantSimulation(scenario)
    clock = scenario.clock
    split = clock.at_day(scenario.training_days)
    stream_from = align_down(clock.end - stream_hours * 3600.0, config.window_seconds)
    lake, warehouse = ReadingLake(paths.lake), Warehouse(paths.warehouse)
    ambient = simulation.ambient()
    dt = config.sample_seconds
    lake.append(
        ReadingBatch.from_samples(SITE_ASSET_ID, {AMBIENT_SIGNAL: series_samples(_before(ambient, stream_from, dt))})
    )
    ambient_train, ambient_history = lake.read_ambient(clock.start, split), lake.read_ambient(clock.start, stream_from)
    processors: dict[str, AssetProcessor] = {}
    episodes: list[TruthEpisode] = []
    tail = (stream_from - dt / 2, clock.end - dt / 2)
    streams = [ambient_telemetry(scenario.site_id, ambient, tail, scenario.seed)]
    for position, run in enumerate(simulation.runs()):
        asset_id = run.spec.asset_id
        profile = asset_profile(run.spec)
        backfill = {signal: series_samples(_before(series, stream_from, dt)) for signal, series in run.signals.items()}
        lake.append(ReadingBatch.from_samples(asset_id, backfill))
        training = build_grid(lake.read_asset(asset_id, clock.start, split), ambient_train, clock.start, split, config)
        processor = AssetProcessor(profile, train(profile, training, config), config)
        history = build_grid(
            lake.read_asset(asset_id, clock.start, stream_from), ambient_history, clock.start, stream_from, config
        )
        persist(warehouse, processor, [processor.process(history)])
        save_asset(warehouse, profile, position, processor.model)
        processors[asset_id] = processor
        episodes += [truth(episode) for episode in run.episodes]
        streams.append(asset_telemetry(scenario.site_id, run, tail, scenario.seed))
        log.info("asset built", extra={"asset_id": asset_id, "model_version": processor.model.version})
    sink = ProcessorSink(processors)
    messages = [Message(item.topic, item.payload) for item in merge_arrivals(streams)]
    consumer = StreamConsumer(InMemoryBroker(messages), lake, sink, set(processors), stream_from, config)
    stats = asyncio.run(consumer.run(until=clock.end))
    alerts = [alert for processor in processors.values() for alert in processor.alerts]
    acted = apply_feedback(alerts, episodes, clock.end, scenario.seed)
    for asset_id, processor in processors.items():
        persist(warehouse, processor, sink.results[asset_id])
        save_runtime(paths, processor)
    save_plant(
        warehouse,
        {
            "site_id": scenario.site_id,
            "site_name": scenario.site_name,
            "start": str(clock.start),
            "training_end": str(split),
            "stream_from": str(stream_from),
            "as_of": str(clock.end),
            "window_seconds": str(config.window_seconds),
            "sample_seconds": str(config.sample_seconds),
            "time_zone": "Asia/Jakarta",
            "synthetic": "true",
            "built_with": app_version(),
        },
    )
    if report_path is not None and report_path.exists():
        save_report(warehouse, EVALUATION_REPORT, json.loads(report_path.read_text(encoding="utf-8")))
    warehouse.close()
    return BuildSummary(len(processors), len(alerts), acted, stats, time.perf_counter() - started, clock.end)
