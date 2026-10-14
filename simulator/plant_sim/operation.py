"""Operating schedules: plant throughput, duty and standby rotation, batch transfers, fan speed control and trips.

The load is a fraction of rated flow for pumps and compressors and a fraction of rated speed for fans; it is
zero whenever the asset is stopped.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .catalogue import AssetSpec, AssetType, Duty
from .clock import DAY, HOUR, BoolArray, FloatArray, SimClock, ar1, rng_for

RATE_LEVELS = (0.68, 0.8, 0.9, 1.0)
ROTATION_DAYS = {"cw": 7.0, "bfw": 5.0, "air": 6.0, "rw": 4.0}
DEFAULT_ROTATION_DAYS = 6.0
TRIPS_PER_DAY = 1.0 / 25.0
FAN_STOP_BELOW = 27.4
FAN_START_ABOVE = 28.2


@dataclass(frozen=True)
class OperatingProfile:
    load: FloatArray
    running: BoolArray


def plant_rate(clock: SimClock, seed: int) -> FloatArray:
    """Site throughput as a fraction of nameplate: held for 6 to 36 hours, then ramped to a new level."""
    rng = rng_for(seed, "plant-rate")
    times = clock.times()
    knots_t = [clock.start - DAY]
    knots_v = [float(rng.choice(RATE_LEVELS))]
    cursor = clock.start + rng.uniform(4.0, 30.0) * HOUR
    while cursor < clock.end + DAY:
        ramp = rng.uniform(0.5, 1.0) * HOUR
        knots_t += [cursor, cursor + ramp]
        knots_v += [knots_v[-1], float(rng.choice(RATE_LEVELS))]
        cursor += ramp + rng.uniform(6.0, 36.0) * HOUR
    return np.asarray(np.interp(times, knots_t, knots_v), dtype=np.float64)


def _trips(clock: SimClock, rng: np.random.Generator) -> BoolArray:
    stopped = np.zeros(clock.n_samples, dtype=np.bool_)
    count = rng.poisson(TRIPS_PER_DAY * clock.days)
    for _ in range(count):
        begin = clock.index_at(clock.start + rng.uniform(0.0, clock.days) * DAY)
        length = int(rng.uniform(1.5, 5.0) * HOUR / clock.sample_seconds)
        stopped[begin : begin + length] = True
    return stopped


def _rotation(spec: AssetSpec, clock: SimClock, seed: int, phase_days: float | None) -> BoolArray:
    period = ROTATION_DAYS.get(spec.group, DEFAULT_ROTATION_DAYS)
    phase = phase_days if phase_days is not None else rng_for(seed, "rotation", spec.group).uniform(0.0, period)
    block = np.floor((clock.times() - clock.start) / (period * DAY) + phase / period).astype(np.int64)
    return np.asarray(((block + spec.group_index) % spec.group_size) < spec.group_running, dtype=np.bool_)


def _batches(clock: SimClock, rng: np.random.Generator) -> tuple[BoolArray, FloatArray]:
    running = np.zeros(clock.n_samples, dtype=np.bool_)
    level = np.zeros(clock.n_samples, dtype=np.float64)
    cursor = clock.start + rng.uniform(0.0, 8.0) * HOUR
    while cursor < clock.end:
        run = rng.uniform(3.0, 9.0) * HOUR
        begin, end = clock.index_at(cursor), clock.index_at(cursor + run)
        running[begin:end] = True
        level[begin:end] = rng.uniform(0.74, 1.0)
        cursor += run + rng.uniform(2.0, 10.0) * HOUR
    return running, level


def _fan_staging(ambient: FloatArray, rate: FloatArray) -> BoolArray:
    running = np.ones(ambient.shape[0], dtype=np.bool_)
    on = True
    for index in range(ambient.shape[0]):
        if on and ambient[index] < FAN_STOP_BELOW and rate[index] < 0.85:
            on = False
        elif not on and (ambient[index] > FAN_START_ABOVE or rate[index] >= 0.85):
            on = True
        running[index] = on
    return running


def operating_profile(
    spec: AssetSpec,
    clock: SimClock,
    rate: FloatArray,
    ambient: FloatArray,
    seed: int,
    phase_days: float | None = None,
) -> OperatingProfile:
    rng = rng_for(seed, "operation", spec.asset_id)
    wander = ar1(clock.n_samples, 0.995, 0.012, rng)
    running = np.ones(clock.n_samples, dtype=np.bool_)
    if spec.duty is Duty.ROTATION:
        running = _rotation(spec, clock, seed, phase_days)
    scale = 0.85 if spec.asset_type is AssetType.COMPRESSOR else 0.94
    load = np.clip(1.0 - scale * (1.0 - rate) + wander, 0.45, 1.05)
    if spec.duty is Duty.CONTINUOUS:
        load = np.clip(0.55 + 0.25 * rate + wander, 0.4, 1.0)
    if spec.duty is Duty.BATCH:
        running, level = _batches(clock, rng)
        load = np.clip(level + wander, 0.5, 1.05)
    if spec.duty in (Duty.VFD_AMBIENT, Duty.VFD_LOAD):
        speed_ambient = 0.55 + 0.05 * (ambient - 27.0) + 0.35 * (rate - 0.82)
        speed_load = 0.5 + 0.48 * rate
        load = np.clip((speed_ambient if spec.duty is Duty.VFD_AMBIENT else speed_load) + wander, 0.4, 1.0)
        if spec.staged:
            running = _fan_staging(ambient, rate)
    if spec.duty is not Duty.BATCH:
        running = running & ~_trips(clock, rng)
    return OperatingProfile(load=np.where(running, load, 0.0), running=running)
