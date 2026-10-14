"""Ambient air temperature at a lowland Javanese site: a daily cycle, day-to-day weather and afternoon rain."""

from __future__ import annotations

import numpy as np

from .clock import DAY, FloatArray, SimClock, ar1, local_hour, rng_for

DAILY_MEAN = 28.4
DAILY_AMPLITUDE = 3.9
PEAK_HOUR = 14.0
RAIN_PROBABILITY = 0.35


def _weather(clock: SimClock, rng: np.random.Generator) -> FloatArray:
    n_days = int(np.ceil(clock.days)) + 2
    offsets = ar1(n_days, 0.6, 0.9, rng)
    centres = clock.start + (np.arange(n_days) - 0.5) * DAY
    return np.asarray(np.interp(clock.times(), centres, offsets), dtype=np.float64)


def _rain(clock: SimClock, rng: np.random.Generator) -> FloatArray:
    times = clock.times()
    cooling = np.zeros(clock.n_samples, dtype=np.float64)
    local_midnight = clock.start - (local_hour(np.array([clock.start]))[0] * 3600.0)
    for day in range(int(np.ceil(clock.days)) + 1):
        if rng.random() > RAIN_PROBABILITY:
            continue
        begin = local_midnight + day * DAY + rng.uniform(12.5, 17.5) * 3600.0
        duration = rng.uniform(1.0, 3.0) * 3600.0
        depth = rng.uniform(2.0, 4.5)
        inside = (times >= begin) & (times <= begin + duration * 2.0)
        phase = (times[inside] - begin) / (duration * 2.0)
        cooling[inside] -= depth * np.sin(np.pi * phase) ** 0.6
    return cooling


def ambient_temperature(clock: SimClock, seed: int) -> FloatArray:
    """True ambient temperature in degC on the clock's sample grid."""
    rng = rng_for(seed, "ambient")
    hours = local_hour(clock.times())
    phase = 2.0 * np.pi * (hours - PEAK_HOUR) / 24.0
    diurnal = DAILY_MEAN + DAILY_AMPLITUDE * np.cos(phase) + 0.7 * np.cos(2.0 * phase + 0.6)
    minute_noise = ar1(clock.n_samples, 0.97, 0.12, rng)
    return np.asarray(diurnal + _weather(clock, rng) + _rain(clock, rng) + minute_noise, dtype=np.float64)
