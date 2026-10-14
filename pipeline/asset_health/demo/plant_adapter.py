"""Adapter from the synthetic plant to the pipeline's contract.

In a plant, asset profiles come from the asset register and the instrument index, and readings arrive over MQTT or
a historian export. Here they come from the simulator's catalogue and runs. Ground truth is converted to plain
episodes, which only the evaluation reads.
"""

from __future__ import annotations

from dataclasses import dataclass

from plant_sim.catalogue import AssetSpec, AssetType
from plant_sim.catalogue import Signal as SimSignal
from plant_sim.plant import AssetRun, SignalSeries
from plant_sim.truth import FaultEpisode

from ..contracts import AssetProfile, Signal, SignalProfile
from ..features.grid import SignalSamples

ZERO_AT_REST = {SimSignal.FLOW, SimSignal.MOTOR_CURRENT}


@dataclass(frozen=True)
class TruthEpisode:
    asset_id: str
    category: str
    fault: str
    signal: str | None
    start: float
    end: float
    failure_at: float | None
    rul_hours_at_end: float | None


def _typical(spec: AssetSpec, signal: SimSignal) -> float:
    typical = {
        SimSignal.VIBRATION: spec.vib_base,
        SimSignal.MOTOR_CURRENT: 0.8 * spec.rated_current,
        SimSignal.FLOW: 0.8 * spec.rated_flow,
    }
    return typical.get(signal, 0.0)


def asset_profile(spec: AssetSpec) -> AssetProfile:
    signals: dict[Signal, SignalProfile] = {}
    for signal, instrument in spec.instruments.items():
        floor = max(instrument.resolution, instrument.noise_abs, instrument.noise_rel * _typical(spec, signal))
        zero_at_rest = signal in ZERO_AT_REST or (
            signal is SimSignal.DISCHARGE_PRESSURE and spec.asset_type is AssetType.FAN
        )
        signals[Signal(str(signal))] = SignalProfile(
            unit=instrument.unit,
            low=instrument.low,
            high=instrument.high,
            resolution=instrument.resolution,
            noise_floor=floor,
            rail_ok_when_stopped=zero_at_rest,
        )
    return AssetProfile(
        asset_id=spec.asset_id,
        name=spec.name,
        area=spec.area,
        asset_type=str(spec.asset_type),
        rated_current=spec.rated_current,
        rated_flow=spec.rated_flow,
        vib_limit=spec.vib_limit,
        vib_background=spec.vib_background,
        signals=signals,
    )


def series_samples(series: SignalSeries) -> SignalSamples:
    return SignalSamples(ts=series.ts, value=series.value, quality=series.quality)


def run_samples(run: AssetRun) -> dict[Signal, SignalSamples]:
    return {Signal(str(signal)): series_samples(series) for signal, series in run.signals.items()}


def truth(episode: FaultEpisode) -> TruthEpisode:
    return TruthEpisode(
        asset_id=episode.asset_id,
        category=str(episode.category),
        fault=episode.fault,
        signal=episode.signal,
        start=episode.start,
        end=episode.end,
        failure_at=episode.failure_at,
        rul_hours_at_end=episode.rul_hours_at_end,
    )
