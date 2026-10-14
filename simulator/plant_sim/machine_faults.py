"""Machine faults and their physical effects on the true process signals.

* Bearing wear: damage grows exponentially with running hours since onset and reaches 1 when vibration at the
  reference load hits the asset's vibration limit; vibration, its scatter, bearing temperature and current rise
* Cavitation (pumps): severity ramps up as the suction strainer clogs and bites at high flow; vibration and its
  scatter rise, head and flow fall and turn noisy
* Misalignment: a step after a maintenance restart that grows slowly; vibration, bearing temperature and
  current rise with load
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from pydantic import BaseModel, ConfigDict

from .catalogue import AssetSpec
from .clock import DAY, HOUR, FloatArray, SimClock
from .operation import OperatingProfile
from .shapes import vibration_shape
from .truth import FaultCategory, FaultEpisode, MachineFault

REFERENCE_LOAD = 0.9


class MachineFaultSpec(BaseModel):
    model_config = ConfigDict(frozen=True)

    asset_id: str
    fault: MachineFault
    start_day: float
    repair_day: float | None = None
    life_hours: float = 240.0
    curvature: float = 3.0
    ramp_days: float = 2.5
    severity: float = 0.6
    growth_per_day: float = 0.03


@dataclass
class FaultEffects:
    vib_add: FloatArray
    vib_noise: FloatArray
    temp_add: FloatArray
    current_mult: FloatArray
    pressure_add: FloatArray
    pressure_noise: FloatArray
    flow_mult: FloatArray
    flow_noise: FloatArray

    @classmethod
    def none(cls, n: int) -> FaultEffects:
        zeros, ones = np.zeros(n, dtype=np.float64), np.ones(n, dtype=np.float64)
        return cls(
            zeros.copy(), zeros.copy(), zeros.copy(), ones.copy(), zeros.copy(), zeros.copy(), ones.copy(), zeros
        )


def bearing_damage(hours_since_onset: FloatArray, life_hours: float, curvature: float) -> FloatArray:
    """Normalised damage: 0 at onset, 1 when vibration at the reference load reaches the limit."""
    grown = np.expm1(curvature * np.maximum(hours_since_onset, 0.0) / life_hours)
    return np.asarray(grown / np.expm1(curvature), dtype=np.float64)


def healthy_vibration_at(spec: AssetSpec, load: float) -> float:
    return spec.vib_base * float(vibration_shape(spec.asset_type, np.array([load]))[0])


def _active(clock: SimClock, fault: MachineFaultSpec) -> tuple[FloatArray, int, int]:
    times = clock.times()
    begin = clock.index_at(clock.at_day(fault.start_day))
    end = clock.index_at(clock.at_day(fault.repair_day)) if fault.repair_day is not None else clock.n_samples
    return times, begin, end


def _bearing(
    spec: AssetSpec, fault: MachineFaultSpec, clock: SimClock, profile: OperatingProfile, effects: FaultEffects
) -> FaultEpisode:
    times, begin, end = _active(clock, fault)
    run_hours = np.cumsum(profile.running) * clock.sample_seconds / HOUR
    since = np.where(np.arange(clock.n_samples) >= begin, run_hours - run_hours[min(begin, clock.n_samples - 1)], 0.0)
    damage = bearing_damage(since, fault.life_hours, fault.curvature)
    window = slice(begin, end)
    excess = spec.vib_limit - healthy_vibration_at(spec, REFERENCE_LOAD)
    load_factor = (0.7 + 0.3 * profile.load[window]) / (0.7 + 0.3 * REFERENCE_LOAD)
    effects.vib_add[window] += np.where(profile.running[window], excess * damage[window] * load_factor, 0.0)
    effects.vib_noise[window] += 0.02 + 0.08 * damage[window]
    effects.temp_add[window] += np.where(profile.running[window], 16.0 * damage[window] ** 1.4, 0.0)
    effects.current_mult[window] *= 1.0 + 0.02 * damage[window]
    failed = np.flatnonzero(since[window] >= fault.life_hours)
    failure_at = float(times[begin + failed[0]]) if failed.size else None
    remaining = None if failed.size or end < clock.n_samples else fault.life_hours - float(since[-1])
    return FaultEpisode(
        asset_id=spec.asset_id,
        category=FaultCategory.MACHINE,
        fault=fault.fault,
        start=float(times[min(begin, clock.n_samples - 1)]),
        end=float(times[end - 1]) if end > begin else float(times[begin]),
        repaired=fault.repair_day is not None,
        failure_at=failure_at,
        life_hours=fault.life_hours,
        rul_hours_at_end=remaining,
    )


def _cavitation(
    spec: AssetSpec, fault: MachineFaultSpec, clock: SimClock, profile: OperatingProfile, effects: FaultEffects
) -> FaultEpisode:
    times, begin, end = _active(clock, fault)
    window = slice(begin, end)
    ramp = np.clip((times[window] - times[min(begin, clock.n_samples - 1)]) / (fault.ramp_days * DAY), 0.0, 1.0)
    bite = np.clip((profile.load[window] - 0.6) / 0.35, 0.15, 1.0)
    severity = np.where(profile.running[window], ramp * bite, 0.0)
    effects.vib_add[window] += 1.6 * severity
    effects.vib_noise[window] += 0.12 * severity
    effects.pressure_add[window] -= 0.07 * spec.rated_pressure * severity
    effects.pressure_noise[window] += 0.025 * spec.rated_pressure * severity
    effects.flow_mult[window] *= 1.0 - 0.06 * severity
    effects.flow_noise[window] += 0.02 * severity
    effects.current_mult[window] *= 1.0 - 0.025 * severity
    effects.temp_add[window] += 1.5 * severity
    return _episode(spec, fault, times, begin, end, clock)


def _misalignment(
    spec: AssetSpec, fault: MachineFaultSpec, clock: SimClock, profile: OperatingProfile, effects: FaultEffects
) -> FaultEpisode:
    times, begin, end = _active(clock, fault)
    window = slice(begin, end)
    days = (times[window] - times[min(begin, clock.n_samples - 1)]) / DAY
    level = (fault.severity + fault.growth_per_day * days) * (0.6 + 0.4 * profile.load[window])
    severity = np.where(profile.running[window], level, 0.0)
    effects.vib_add[window] += 1.5 * severity
    effects.temp_add[window] += 7.0 * severity
    effects.current_mult[window] *= 1.0 + 0.04 * severity
    return _episode(spec, fault, times, begin, end, clock)


def _episode(
    spec: AssetSpec, fault: MachineFaultSpec, times: FloatArray, begin: int, end: int, clock: SimClock
) -> FaultEpisode:
    return FaultEpisode(
        asset_id=spec.asset_id,
        category=FaultCategory.MACHINE,
        fault=fault.fault,
        start=float(times[min(begin, clock.n_samples - 1)]),
        end=float(times[end - 1]) if end > begin else float(times[begin]),
        repaired=fault.repair_day is not None,
    )


INJECTORS = {
    MachineFault.BEARING_WEAR: _bearing,
    MachineFault.CAVITATION: _cavitation,
    MachineFault.MISALIGNMENT: _misalignment,
}


def apply_machine_faults(
    spec: AssetSpec, faults: list[MachineFaultSpec], clock: SimClock, profile: OperatingProfile
) -> tuple[FaultEffects, list[FaultEpisode]]:
    effects = FaultEffects.none(clock.n_samples)
    episodes = [INJECTORS[fault.fault](spec, fault, clock, profile, effects) for fault in faults]
    return effects, episodes
