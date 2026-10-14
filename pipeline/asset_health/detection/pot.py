"""Alert limits from extreme value theory: the peaks-over-threshold method.

Above an initial threshold ``u`` (a high empirical quantile of healthy scores), exceedances follow a generalised
Pareto distribution. Consecutive windows are correlated, so exceedances are declustered first (runs separated by
fewer than ``run_length`` windows below ``u`` form one cluster, represented by its peak), and the target counts
alert episodes per window rather than single windows. The limit ``z`` solves

    target = (peaks / n) * (1 + shape * (z - u) / scale) ** (-1 / shape)

so it can sit beyond the largest healthy score seen, which a plain quantile cannot. Maximum likelihood needs a
reasonable number of peaks; with fewer, the method of moments is steadier, and with almost none the limit falls
back to an extrapolation beyond the observed maximum and says so in its ``method``. The shape is capped: a few
peaks easily suggest a heavier tail than the data has, and a bounded score such as the Isolation Forest's cannot
have a heavy tail at all, so its shape is held at or below zero.
"""

from __future__ import annotations

import math
import warnings
from dataclasses import dataclass

import numpy as np
from scipy.stats import genpareto

from ..arrays import FloatArray

GPD, MOMENTS, EMPIRICAL = "gpd", "moments", "empirical"
SHAPE_BOUNDS = (-0.5, 0.25)
BOUNDED_MAX_SHAPE = 0.0
MIN_TAIL_PEAKS = 4


@dataclass(frozen=True)
class PotThreshold:
    level: float
    initial: float
    scale: float
    shape: float
    n: int
    peaks: int
    target_rate: float
    method: str
    median: float

    def index(self, scores: FloatArray) -> FloatArray:
        """0 at the median healthy score, 1 at the alert limit."""
        span = max(self.level - self.median, 1e-12)
        return np.asarray((scores - self.median) / span, dtype=np.float64)


def decluster_peaks(scores: FloatArray, threshold: float, run_length: int) -> FloatArray:
    peaks: list[float] = []
    current: float | None = None
    below = 0
    for value in scores:
        if value > threshold:
            current = value if current is None else max(current, float(value))
            below = 0
        elif current is not None:
            below += 1
            if below >= run_length:
                peaks.append(current)
                current = None
    if current is not None:
        peaks.append(current)
    return np.asarray(peaks, dtype=np.float64)


def fit_moments(excesses: FloatArray, max_shape: float = SHAPE_BOUNDS[1]) -> tuple[float, float, str]:
    mean, variance = float(np.mean(excesses)), float(np.var(excesses))
    ratio = mean * mean / variance if variance > 0 else 1.0
    shape = float(np.clip(0.5 * (1.0 - ratio), SHAPE_BOUNDS[0], max_shape))
    return shape, max(mean * (1.0 - shape), 1e-12), MOMENTS


def _fixed_shape_scale(excesses: FloatArray, shape: float) -> float:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return float(genpareto.fit(excesses, fc=shape, floc=0.0)[2])


def fit_gpd(excesses: FloatArray, max_shape: float = SHAPE_BOUNDS[1]) -> tuple[float, float, str]:
    """Maximum likelihood with the shape held at ``max_shape`` when the free estimate exceeds it."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            shape, _, scale = genpareto.fit(excesses, floc=0.0)
        if math.isfinite(shape) and shape > max_shape:
            shape, scale = max_shape, _fixed_shape_scale(excesses, max_shape)
        if math.isfinite(shape) and math.isfinite(scale) and scale > 0 and shape >= SHAPE_BOUNDS[0]:
            return float(shape), float(scale), GPD
    except (ValueError, RuntimeError, FloatingPointError):
        pass
    return fit_moments(excesses, max_shape)


def gpd_level(initial: float, scale: float, shape: float, rate_ratio: float) -> float:
    if abs(shape) < 1e-6:
        return float(initial - scale * math.log(rate_ratio))
    return float(initial + scale / shape * (rate_ratio ** (-shape) - 1.0))


def pot_threshold(
    scores: FloatArray,
    target_rate: float,
    initial_quantile: float = 0.85,
    run_length: int = 3,
    min_peaks: int = 10,
    bounded: bool = False,
) -> PotThreshold:
    """``bounded`` scores (an Isolation Forest score cannot exceed 1) get a tail shape of at most zero."""
    values = scores[np.isfinite(scores)]
    n = int(values.size)
    median = float(np.median(values))
    initial = float(np.quantile(values, initial_quantile))
    peaks = decluster_peaks(values, initial, run_length)
    if peaks.size < MIN_TAIL_PEAKS:
        top = float(values.max())
        return PotThreshold(
            top + (top - initial), initial, 0.0, 0.0, n, int(peaks.size), target_rate, EMPIRICAL, median
        )
    max_shape = BOUNDED_MAX_SHAPE if bounded else SHAPE_BOUNDS[1]
    fit = fit_gpd if peaks.size >= min_peaks else fit_moments
    shape, scale, method = fit(peaks - initial, max_shape)
    rate_ratio = target_rate * n / peaks.size
    level = initial if rate_ratio >= 1.0 else gpd_level(initial, scale, shape, rate_ratio)
    return PotThreshold(level, initial, scale, shape, n, int(peaks.size), target_rate, method, median)


def episode_rate(scores: FloatArray, level: float, run_length: int) -> float:
    values = scores[np.isfinite(scores)]
    if values.size == 0:
        return 0.0
    return float(decluster_peaks(values, level, run_length).size / values.size)
