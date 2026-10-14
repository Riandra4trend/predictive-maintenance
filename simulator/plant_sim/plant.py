"""Run a scenario: one asset at a time, so a whole plant never has to sit in memory at once.

Each asset's series is deterministic for a given scenario seed and asset id. A bearing that reaches its
vibration limit trips the machine, which stays down until the scheduled repair (or the end of the run).
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass

import numpy as np

from .ambient import ambient_temperature
from .artefacts import (
    add_noise,
    dropout_mask,
    jitter,
    quality_flags,
    quantise_and_clip,
    random_loss,
)
from .catalogue import SIGNALS, AssetSpec, Instrument, Signal, catalogue_by_id
from .clock import BoolArray, FloatArray, Int8Array, SimClock, rng_for
from .machine_faults import apply_machine_faults
from .operation import OperatingProfile, operating_profile, plant_rate
from .physics import true_signals
from .scenario import Scenario
from .sensor_faults import apply_after_quantising, apply_before_quantising, sensor_episode
from .truth import FaultEpisode, MachineFault

AMBIENT_INSTRUMENT = Instrument(unit="degC", low=-10.0, high=60.0, resolution=0.1, noise_abs=0.1)


@dataclass(frozen=True)
class SignalSeries:
    ts: FloatArray
    value: FloatArray
    quality: Int8Array


@dataclass(frozen=True)
class AssetRun:
    spec: AssetSpec
    signals: dict[Signal, SignalSeries]
    running: BoolArray
    load: FloatArray
    episodes: list[FaultEpisode]


def _trip_on_failure(
    profile: OperatingProfile, episodes: list[FaultEpisode], clock: SimClock, repairs: dict[str, float | None]
) -> tuple[OperatingProfile, list[FaultEpisode]]:
    running, load = profile.running.copy(), profile.load.copy()
    updated: list[FaultEpisode] = []
    for episode in episodes:
        if episode.fault == MachineFault.BEARING_WEAR and episode.failure_at is not None:
            begin = clock.index_at(episode.failure_at)
            repair_day = repairs.get(episode.fault)
            end = clock.index_at(clock.at_day(repair_day)) if repair_day is not None else clock.n_samples
            running[begin:end] = False
            load[begin:end] = 0.0
            episode = episode.model_copy(update={"end": episode.failure_at})
        updated.append(episode)
    return OperatingProfile(load=load, running=running), updated


class PlantSimulation:
    def __init__(self, scenario: Scenario) -> None:
        self.scenario = scenario
        self.clock = scenario.clock
        self.catalogue = catalogue_by_id(scenario.catalogue)
        self.rate = plant_rate(self.clock, scenario.seed)
        self.ambient_true = ambient_temperature(self.clock, scenario.seed)

    def asset_ids(self) -> list[str]:
        return [spec.asset_id for spec in self.scenario.catalogue]

    def ambient(self) -> SignalSeries:
        rng = rng_for(self.scenario.seed, "ambient-measure")
        values = quantise_and_clip(add_noise(self.ambient_true, AMBIENT_INSTRUMENT, rng), AMBIENT_INSTRUMENT)
        missing = random_loss(self.clock.n_samples, rng)
        quality = quality_flags(missing, rng)
        times = jitter(self.clock.times(), rng)
        keep = ~missing
        return SignalSeries(ts=times[keep], value=values[keep], quality=quality[keep])

    def _measure(self, spec: AssetSpec, signal: Signal, true: FloatArray, outage: BoolArray) -> SignalSeries:
        seed, clock = self.scenario.seed, self.clock
        rng = rng_for(seed, "measure", spec.asset_id, signal)
        instrument = spec.instruments[signal]
        faults = [f for f in self.scenario.sensor_faults if f.asset_id == spec.asset_id and f.signal is signal]
        values = add_noise(true, instrument, rng)
        fault_rng = rng_for(seed, "sensor-fault", spec.asset_id, signal)
        for fault in faults:
            values = apply_before_quantising(values, clock, fault, instrument, fault_rng)
        values = quantise_and_clip(values, instrument)
        for fault in faults:
            values = apply_after_quantising(values, clock, fault, instrument)
        missing = outage | random_loss(clock.n_samples, rng)
        quality = quality_flags(missing, rng)
        times = jitter(clock.times(), rng)
        keep = ~missing
        return SignalSeries(ts=times[keep], value=values[keep], quality=quality[keep])

    def run_asset(self, asset_id: str) -> AssetRun:
        spec, seed, clock = self.catalogue[asset_id], self.scenario.seed, self.clock
        phase = self.scenario.rotation_phase_days.get(spec.group)
        profile = operating_profile(spec, clock, self.rate, self.ambient_true, seed, phase)
        machine = [fault for fault in self.scenario.machine_faults if fault.asset_id == asset_id]
        effects, episodes = apply_machine_faults(spec, machine, clock, profile)
        repairs: dict[str, float | None] = {str(fault.fault): fault.repair_day for fault in machine}
        profile, episodes = _trip_on_failure(profile, episodes, clock, repairs)
        physics_rng = rng_for(seed, "physics", asset_id)
        true = true_signals(spec, profile, self.ambient_true, effects, physics_rng, clock.sample_seconds)
        outage = dropout_mask(clock.n_samples, clock.sample_seconds, rng_for(seed, "outage", asset_id))
        signals = {signal: self._measure(spec, signal, true[signal], outage) for signal in SIGNALS}
        sensor = [sensor_episode(clock, f) for f in self.scenario.sensor_faults if f.asset_id == asset_id]
        return AssetRun(
            spec=spec, signals=signals, running=profile.running, load=profile.load, episodes=episodes + sensor
        )

    def runs(self) -> Iterator[AssetRun]:
        for asset_id in self.asset_ids():
            yield self.run_asset(asset_id)


def running_hours(run: AssetRun, sample_seconds: int) -> FloatArray:
    return np.asarray(np.cumsum(run.running) * sample_seconds / 3600.0, dtype=np.float64)
