from __future__ import annotations

import asyncio
import copy
import json
from datetime import UTC, datetime

import numpy as np
import pytest
from asset_health.config import PipelineConfig
from asset_health.contracts import Reading
from asset_health.demo.plant_adapter import asset_profile, run_samples, series_samples
from asset_health.features.grid import WindowGrid, build_grid
from asset_health.ingest.batch import ingest_batch
from asset_health.ingest.stream import InMemoryBroker, Message, StreamConsumer
from asset_health.processing.processor import AssetProcessor, WindowResults
from asset_health.processing.training import train
from asset_health.storage.lake import ReadingLake
from plant_sim.plant import PlantSimulation
from plant_sim.telemetry import ambient_telemetry, asset_telemetry, iso_utc, merge_arrivals
from pydantic import ValidationError
from sim_helpers import small_scenario

CONFIG = PipelineConfig()
T0 = 1_788_220_800.0


class Recorder:
    def __init__(self) -> None:
        self.windows: list[tuple[str, float]] = []

    def on_window(self, asset_id: str, grid: WindowGrid) -> None:
        self.windows.append((asset_id, float(grid.starts[0])))


def _message(asset: str, signal: str, ts: float, value: float, topic_asset: str | None = None) -> Message:
    body = json.dumps({"asset_id": asset, "signal": signal, "ts": iso_utc(ts), "value": value, "quality": 0})
    return Message(f"plant/KRW/area/{topic_asset or asset}/{signal}", body)


def test_readings_are_validated_at_the_boundary():
    with pytest.raises(ValidationError):
        Reading(asset_id="P-900", signal="flow", ts=datetime(2026, 9, 1), value=1.0)
    with pytest.raises(ValidationError):
        Reading(asset_id="P-900", signal="pressure", ts=datetime(2026, 9, 1, tzinfo=UTC), value=1.0)
    with pytest.raises(ValidationError):
        Reading(asset_id="P-900", signal="flow", ts=datetime(2026, 9, 1, tzinfo=UTC), value=float("nan"))


def test_batch_ingestion_counts_duplicates_and_unknown_assets(tmp_path):
    lake = ReadingLake(tmp_path / "lake")
    stamp = datetime.fromtimestamp(T0, tz=UTC)
    readings = [
        Reading(asset_id="P-900", signal="flow", ts=stamp, value=1.0),
        Reading(asset_id="P-900", signal="flow", ts=stamp, value=2.0),
        Reading(asset_id="X-1", signal="flow", ts=stamp, value=3.0),
    ]
    outcome = ingest_batch(lake, readings, {"P-900"})
    assert (outcome.received, outcome.accepted, outcome.duplicates, outcome.unknown_assets) == (3, 1, 1, 1)


def test_the_stream_reorders_drops_duplicates_rejects_bad_messages_and_counts_late_ones(tmp_path):
    messages = [_message("P-900", "flow", T0 + 60 * minute + 2, 10.0) for minute in (2, 0, 1, 31, 62, 95)]
    messages.insert(3, messages[0])
    messages.append(_message("P-900", "flow", T0 + 5, 10.0))
    messages.append(Message("plant/KRW/area/P-900/flow", "{not json"))
    messages.append(_message("P-900", "flow", T0 + 300, 1.0, topic_asset="P-901"))
    messages.append(_message("Q-1", "flow", T0 + 300, 1.0))
    recorder = Recorder()
    consumer = StreamConsumer(
        InMemoryBroker(messages), ReadingLake(tmp_path / "lake"), recorder, {"P-900"}, T0, CONFIG, lateness_seconds=600
    )
    stats = asyncio.run(consumer.run(until=T0 + 7200))
    assert stats.duplicates == 1
    assert stats.late == 1
    assert (stats.invalid, stats.unknown) == (2, 1)
    assert stats.stored == 7
    assert recorder.windows == [("P-900", T0 + i * 1800) for i in range(4)]


def test_streaming_and_batch_paths_produce_the_same_windows(tmp_path):
    scenario = small_scenario(asset_ids=("F-401A",), days=4.0)
    simulation = PlantSimulation(scenario)
    run = simulation.run_asset("F-401A")
    ambient = simulation.ambient()
    profile, samples, clock = asset_profile(run.spec), run_samples(run), scenario.clock
    split = clock.at_day(3.0)
    processor = AssetProcessor(
        profile,
        train(profile, build_grid(samples, series_samples(ambient), clock.start, split, CONFIG), CONFIG),
        CONFIG,
    )
    streamed = copy.deepcopy(processor)
    batch = processor.process(build_grid(samples, series_samples(ambient), split, clock.end, CONFIG))

    class Sink:
        def __init__(self) -> None:
            self.results: list[WindowResults] = []

        def on_window(self, asset_id: str, grid: WindowGrid) -> None:
            self.results.append(streamed.process(grid))

    sink = Sink()
    half = CONFIG.sample_seconds / 2
    window = (split - half, clock.end - half)
    arrivals = merge_arrivals([asset_telemetry("KRW", run, window, 1), ambient_telemetry("KRW", ambient, window, 1)])
    messages = [Message(item.topic, item.payload) for item in arrivals]
    consumer = StreamConsumer(InMemoryBroker(messages), ReadingLake(tmp_path / "lake"), sink, {"F-401A"}, split, CONFIG)
    stats = asyncio.run(consumer.run(until=clock.end))
    assert stats.late == 0
    assert stats.duplicates > 0
    stream_index = np.concatenate([result.anomaly_index for result in sink.results])
    np.testing.assert_allclose(stream_index, batch.anomaly_index, rtol=1e-9, atol=1e-9, equal_nan=True)
    np.testing.assert_array_equal(np.concatenate([r.status for r in sink.results]), batch.status)
    assert [a.alert_id for a in streamed.alerts] == [a.alert_id for a in processor.alerts]
