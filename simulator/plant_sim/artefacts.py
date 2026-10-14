"""Measurement artefacts: transmitter noise, rounding, range clipping, communication dropouts and jitter.

Dropouts remove every signal of an asset at once (a gateway or network outage); random single losses remove one
sample of one signal. Timestamps carry the source clock's jitter of a few seconds. Samples next to a dropout are
sometimes flagged with uncertain quality, as an OPC UA server would.
"""

from __future__ import annotations

import numpy as np

from .catalogue import Instrument
from .clock import DAY, BoolArray, FloatArray, Int8Array

DROPOUTS_PER_DAY = 0.35
DROPOUT_MEAN_MINUTES = 25.0
DROPOUT_MAX_MINUTES = 240.0
RANDOM_LOSS = 0.003
JITTER_SECONDS = 4.0
QUALITY_GOOD = 0
QUALITY_UNCERTAIN = 1
QUALITY_BAD = 2


def add_noise(true: FloatArray, instrument: Instrument, rng: np.random.Generator) -> FloatArray:
    n = true.shape[0]
    noise = instrument.noise_abs * rng.standard_normal(n) + instrument.noise_rel * true * rng.standard_normal(n)
    return np.asarray(true + noise, dtype=np.float64)


def quantise_and_clip(values: FloatArray, instrument: Instrument) -> FloatArray:
    rounded = np.round(values / instrument.resolution) * instrument.resolution
    return np.asarray(np.clip(rounded, instrument.low, instrument.high), dtype=np.float64)


def dropout_mask(n: int, sample_seconds: int, rng: np.random.Generator) -> BoolArray:
    missing = np.zeros(n, dtype=np.bool_)
    days = n * sample_seconds / DAY
    for _ in range(rng.poisson(DROPOUTS_PER_DAY * days)):
        begin = int(rng.integers(0, n))
        minutes = min(rng.exponential(DROPOUT_MEAN_MINUTES), DROPOUT_MAX_MINUTES)
        missing[begin : begin + max(1, int(minutes * 60 / sample_seconds))] = True
    return missing


def random_loss(n: int, rng: np.random.Generator) -> BoolArray:
    return np.asarray(rng.random(n) < RANDOM_LOSS, dtype=np.bool_)


def jitter(times: FloatArray, rng: np.random.Generator) -> FloatArray:
    return np.asarray(times + rng.uniform(-JITTER_SECONDS, JITTER_SECONDS, times.shape[0]), dtype=np.float64)


def quality_flags(missing: BoolArray, rng: np.random.Generator) -> Int8Array:
    edges = np.zeros(missing.shape[0], dtype=np.bool_)
    edges[:-1] |= missing[1:] & ~missing[:-1]
    edges[1:] |= missing[:-1] & ~missing[1:]
    flagged = edges & (rng.random(missing.shape[0]) < 0.5)
    return np.asarray(np.where(flagged, QUALITY_UNCERTAIN, QUALITY_GOOD), dtype=np.int8)
