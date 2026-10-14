"""Sensor faults: the machine is fine but the reading is not.

* Stuck: the transmitter freezes and repeats its last value exactly while the process keeps moving
* Flatline: a broken loop or cable pins the reading to a range rail (an open RTD reads the top of its range)
* Drift: a slowly growing bias, for example an ageing RTD or a pressure transmitter losing calibration
* Spikes: isolated impossible samples from a loose connection or electrical interference
"""

from __future__ import annotations

import numpy as np
from pydantic import BaseModel, ConfigDict

from .catalogue import Instrument, Signal
from .clock import DAY, FloatArray, SimClock
from .truth import FaultCategory, FaultEpisode, SensorFault


class SensorFaultSpec(BaseModel):
    model_config = ConfigDict(frozen=True)

    asset_id: str
    signal: Signal
    fault: SensorFault
    start_day: float
    end_day: float | None = None
    drift_per_day: float = 0.0
    spike_rate: float = 0.03


def _span(clock: SimClock, fault: SensorFaultSpec) -> tuple[int, int]:
    begin = clock.index_at(clock.at_day(fault.start_day))
    end = clock.index_at(clock.at_day(fault.end_day)) if fault.end_day is not None else clock.n_samples
    return begin, end


def _last_good(values: FloatArray, begin: int) -> float:
    earlier = values[:begin][np.isfinite(values[:begin])]
    return float(earlier[-1]) if earlier.size else float(np.nanmedian(values))


def apply_before_quantising(
    values: FloatArray, clock: SimClock, fault: SensorFaultSpec, instrument: Instrument, rng: np.random.Generator
) -> FloatArray:
    """Drift and spikes act on the analogue value, before the transmitter rounds it."""
    out = values.copy()
    begin, end = _span(clock, fault)
    if fault.fault is SensorFault.DRIFT:
        elapsed_days = (clock.times()[begin:end] - clock.at_day(fault.start_day)) / DAY
        out[begin:end] += fault.drift_per_day * elapsed_days
    if fault.fault is SensorFault.SPIKES:
        hits = begin + np.flatnonzero(rng.random(end - begin) < fault.spike_rate)
        span = instrument.high - instrument.low
        jump = np.abs(out[hits]) * rng.uniform(0.4, 1.2, hits.size) + rng.uniform(0.05, 0.15, hits.size) * span
        sign = np.where(rng.random(hits.size) < 0.7, 1.0, -1.0)
        out[hits] += sign * jump
    return out


def apply_after_quantising(
    values: FloatArray, clock: SimClock, fault: SensorFaultSpec, instrument: Instrument
) -> FloatArray:
    """Stuck and flatline readings repeat one exact value, so they are applied to the rounded reading."""
    out = values.copy()
    begin, end = _span(clock, fault)
    if fault.fault is SensorFault.STUCK:
        out[begin:end] = _last_good(values, begin)
    if fault.fault is SensorFault.FLATLINE:
        rail = instrument.high if fault.signal is Signal.BEARING_TEMP else instrument.low
        out[begin:end] = rail
    return out


def sensor_episode(clock: SimClock, fault: SensorFaultSpec) -> FaultEpisode:
    begin, end = _span(clock, fault)
    times = clock.times()
    return FaultEpisode(
        asset_id=fault.asset_id,
        category=FaultCategory.SENSOR,
        fault=fault.fault,
        signal=fault.signal,
        start=float(times[min(begin, clock.n_samples - 1)]),
        end=float(times[end - 1]) if end > begin else float(times[begin]),
        repaired=fault.end_day is not None,
    )
