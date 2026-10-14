"""Simulation clock and deterministic random streams.

Time is UTC epoch seconds on a regular sample grid; the plant's local time is WIB (UTC+7). Every random
draw comes from a stream keyed by the scenario seed and a name, so changing one fault never changes the noise
of another asset.
"""

from __future__ import annotations

import zlib
from dataclasses import dataclass
from datetime import UTC, datetime

import numpy as np
from numpy.typing import NDArray

FloatArray = NDArray[np.float64]
BoolArray = NDArray[np.bool_]
IntArray = NDArray[np.int64]
Int8Array = NDArray[np.int8]

SAMPLE_SECONDS = 60
HOUR = 3600.0
DAY = 86400.0
WIB_OFFSET_HOURS = 7.0


@dataclass(frozen=True)
class SimClock:
    start: float
    days: float
    sample_seconds: int = SAMPLE_SECONDS

    @property
    def n_samples(self) -> int:
        return round(self.days * DAY / self.sample_seconds)

    @property
    def end(self) -> float:
        return self.start + self.n_samples * self.sample_seconds

    def times(self) -> FloatArray:
        return self.start + np.arange(self.n_samples, dtype=np.float64) * self.sample_seconds

    def at_day(self, day: float) -> float:
        return self.start + day * DAY

    def index_at(self, time: float) -> int:
        index = int(np.ceil((time - self.start) / self.sample_seconds))
        return min(max(index, 0), self.n_samples)


def epoch(year: int, month: int, day: int, hour: int = 0, minute: int = 0) -> float:
    return datetime(year, month, day, hour, minute, tzinfo=UTC).timestamp()


def local_hour(times: FloatArray) -> FloatArray:
    return np.asarray((times / HOUR + WIB_OFFSET_HOURS) % 24.0, dtype=np.float64)


def rng_for(seed: int, *keys: str) -> np.random.Generator:
    return np.random.default_rng([seed, *(zlib.crc32(key.encode("utf-8")) for key in keys)])


def ar1(n: int, phi: float, sd: float, rng: np.random.Generator) -> FloatArray:
    """A stationary AR(1) series with the given lag-one correlation and marginal standard deviation."""
    shocks = rng.normal(0.0, sd * np.sqrt(1.0 - phi * phi), n)
    out = np.empty(n, dtype=np.float64)
    level = rng.normal(0.0, sd)
    for index in range(n):
        level = phi * level + shocks[index]
        out[index] = level
    return out
