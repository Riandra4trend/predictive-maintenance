"""Run synthetic plants and run-to-failure trajectories through the pipeline and score the results.

Each asset is trained on its scenario's healthy history and then processed from the start of the run, exactly as
the demo build does, but in memory and without storage; only alerts opened after the training period count.
Plants share asset tags and start times, so every record is tagged with its plant before alerts are matched to
faults. Everything here is synthetic.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, replace

from plant_sim.clock import DAY
from plant_sim.plant import AssetRun, PlantSimulation, running_hours
from plant_sim.run_to_failure import run_to_failure_scenarios
from plant_sim.scenario import Scenario, evaluation_scenario

from ..config import PipelineConfig
from ..demo.plant_adapter import TruthEpisode, asset_profile, run_samples, series_samples, truth
from ..errors import InsufficientHistoryError
from ..features.grid import SignalSamples, build_grid
from ..processing.processor import AssetProcessor
from ..processing.training import train
from ..rul.exponential import OK
from .events import AlertRecord, DetectionMetrics, detection_metrics
from .rul_metrics import RulMetrics, RulPoint, rul_metrics

log = logging.getLogger("asset_health.evaluation")


@dataclass(frozen=True)
class DetectionRun:
    metrics: DetectionMetrics
    plants: int
    assets: int
    unmonitored: int
    realized_calibration: float


def process_run(
    run: AssetRun, ambient: SignalSamples, scenario: Scenario, config: PipelineConfig
) -> AssetProcessor | None:
    clock = scenario.clock
    split = clock.at_day(scenario.training_days)
    profile = asset_profile(run.spec)
    samples = run_samples(run)
    try:
        model = train(profile, build_grid(samples, ambient, clock.start, split, config), config)
    except InsufficientHistoryError:
        log.warning("asset not monitored", extra={"asset_id": run.spec.asset_id, "scenario": scenario.name})
        return None
    processor = AssetProcessor(profile, model, config)
    processor.process(build_grid(samples, ambient, clock.start, clock.end, config))
    return processor


def records(processor: AssetProcessor, plant: str = "", after: float = 0.0) -> list[AlertRecord]:
    return [
        AlertRecord(f"{plant}{a.asset_id}", str(a.kind), a.opened_at, a.signal, a.sensor_status)
        for a in processor.alerts
        if a.opened_at >= after
    ]


def evaluate_detection(seeds: list[int], config: PipelineConfig) -> DetectionRun:
    alerts: list[AlertRecord] = []
    episodes: list[TruthEpisode] = []
    asset_days, assets, unmonitored, calibration = 0.0, 0, 0, []
    for seed in seeds:
        scenario = evaluation_scenario(seed)
        simulation = PlantSimulation(scenario)
        ambient = series_samples(simulation.ambient())
        days = scenario.days - scenario.training_days
        for asset_id in simulation.asset_ids():
            run = simulation.run_asset(asset_id)
            processor = process_run(run, ambient, scenario, config)
            assets += 1
            if processor is None:
                unmonitored += 1
                continue
            plant = f"{scenario.name}/"
            alerts += records(processor, plant, scenario.clock.at_day(scenario.training_days))
            episodes += [replace(truth(episode), asset_id=f"{plant}{episode.asset_id}") for episode in run.episodes]
            asset_days += days
            calibration.append(processor.model.realized_alerts_per_day())
        log.info("evaluation plant done", extra={"seed": seed, "alerts": len(alerts)})
    return DetectionRun(
        metrics=detection_metrics(alerts, episodes, asset_days),
        plants=len(seeds),
        assets=assets,
        unmonitored=unmonitored,
        realized_calibration=sum(calibration) / len(calibration) if calibration else float("nan"),
    )


def _rul_points(run: AssetRun, processor: AssetProcessor, scenario: Scenario, config: PipelineConfig) -> list[RulPoint]:
    episode = run.episodes[0]
    if episode.life_hours is None or episode.failure_at is None:
        return []
    clock = scenario.clock
    hours = running_hours(run, clock.sample_seconds)
    onset_hours = hours[min(clock.index_at(episode.start), hours.size - 1)]
    points: list[RulPoint] = []
    for estimate in processor.rul.estimates:
        known = estimate.as_of + config.window_seconds
        if estimate.status != OK or estimate.p50 is None or known >= episode.failure_at:
            continue
        index = min(clock.index_at(known), hours.size - 1)
        true_rul = episode.life_hours - (hours[index] - onset_hours)
        if true_rul > 0 and estimate.p10 is not None and estimate.p90 is not None:
            points.append(
                RulPoint(scenario.name, float(true_rul), episode.life_hours, estimate.p10, estimate.p50, estimate.p90)
            )
    return points


def evaluate_rul(count: int, seed: int, config: PipelineConfig) -> RulMetrics:
    points: list[RulPoint] = []
    lives: dict[str, float] = {}
    for scenario in run_to_failure_scenarios(count, seed):
        simulation = PlantSimulation(scenario)
        run = simulation.run_asset(scenario.catalogue[0].asset_id)
        processor = process_run(run, series_samples(simulation.ambient()), scenario, config)
        life = run.episodes[0].life_hours
        if processor is None or life is None:
            continue
        lives[scenario.name] = life
        points += _rul_points(run, processor, scenario, config)
    return rul_metrics(points, count, lives)


def evaluation_days(scenario: Scenario) -> float:
    return (scenario.clock.end - scenario.clock.at_day(scenario.training_days)) / DAY
