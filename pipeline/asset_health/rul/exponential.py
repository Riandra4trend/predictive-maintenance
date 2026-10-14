"""Remaining useful life from an exponential degradation fit with a moving-block bootstrap.

From the onset, the health indicator is fitted as ``hi(t) = a + theta * exp(beta * t)`` in running hours, so
stopped time does not count as wear, and the crossing of the limit is the end of life. The asymptote ``a`` is free
(bounded near the healthy baseline): a degradation that began before the detected onset leaves the curve already
above baseline, and pinning ``a`` to the baseline would bend the fit too steeply and shorten the estimate.
Residuals of a degrading machine are autocorrelated, so they are resampled in contiguous blocks, added back to
the fit and refitted; the spread of the refitted crossings is the RUL distribution. All replicates are fitted at
once by a vectorised Levenberg-Marquardt. A short, flat or poorly fitting trend returns no estimate rather than a
falsely precise one.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from ..arrays import FloatArray

OK, INSUFFICIENT, NO_TREND, POOR_FIT, BEYOND = "ok", "insufficient_data", "no_trend", "poor_fit", "beyond_horizon"
THETA_BOUNDS = (1e-6, 50.0)
BETA_BOUNDS = (1e-5, 2.0)
EXPONENT_CAP = 50.0
ITERATIONS = 30
MAX_POINTS = 160
BAND_POINTS = 40
ASYMPTOTE_STEPS = (0.0, 0.1, 0.25, 0.5, 0.8)


@dataclass(frozen=True)
class RulFit:
    status: str
    asymptote: float = math.nan
    theta: float = math.nan
    beta: float = math.nan
    r2: float = math.nan
    p10: float = math.nan
    p50: float = math.nan
    p90: float = math.nan
    samples: FloatArray = field(default_factory=lambda: np.empty(0))
    band_hours: FloatArray = field(default_factory=lambda: np.empty(0))
    band: FloatArray = field(default_factory=lambda: np.empty((0, 3)))


@dataclass(frozen=True)
class Bounds:
    low: FloatArray
    high: FloatArray

    @classmethod
    def around(cls, baseline: float, hi: FloatArray) -> Bounds:
        span = max(float(np.max(hi)) - baseline, 0.05)
        return cls(
            np.array([max(0.0, baseline - span), THETA_BOUNDS[0], BETA_BOUNDS[0]]),
            np.array([baseline + 0.25 * span, THETA_BOUNDS[1], BETA_BOUNDS[1]]),
        )


def curve(params: FloatArray, hours: FloatArray) -> FloatArray:
    """Rows of params are (a, theta, beta); returns [replicates, hours]."""
    grow = np.exp(np.minimum(params[:, 2:3] * hours[None, :], EXPONENT_CAP))
    return np.asarray(params[:, 0:1] + params[:, 1:2] * grow, dtype=np.float64)


def _sse(y: FloatArray, hours: FloatArray, params: FloatArray) -> FloatArray:
    return np.asarray(((y - curve(params, hours)) ** 2).sum(axis=1), dtype=np.float64)


def levenberg_marquardt(hours: FloatArray, y: FloatArray, start: FloatArray, bounds: Bounds) -> FloatArray:
    """Fit every row of ``y`` [replicates, points] from ``start`` [replicates, 3] inside ``bounds``."""
    params = start.copy()
    damping = np.full(params.shape[0], 1e-3)
    current = _sse(y, hours, params)
    count = float(hours.size)
    for _ in range(ITERATIONS):
        grow = np.exp(np.minimum(params[:, 2:3] * hours[None, :], EXPONENT_CAP))
        residual = y - params[:, 0:1] - params[:, 1:2] * grow
        slope = params[:, 1:2] * hours[None, :] * grow
        s1, s2 = grow.sum(axis=1), slope.sum(axis=1)
        s11, s12, s22 = (grow * grow).sum(axis=1), (grow * slope).sum(axis=1), (slope * slope).sum(axis=1)
        normal = np.stack(
            [
                np.stack([np.full_like(s1, count), s1, s2], axis=1),
                np.stack([s1, s11, s12], axis=1),
                np.stack([s2, s12, s22], axis=1),
            ],
            axis=1,
        )
        gradient = np.stack(
            [residual.sum(axis=1), (grow * residual).sum(axis=1), (slope * residual).sum(axis=1)], axis=1
        )
        diagonal = np.stack([np.full_like(s1, count), s11, s22], axis=1) * damping[:, None] + 1e-12
        system = normal + diagonal[:, :, None] * np.eye(3)[None, :, :]
        step = np.linalg.solve(system, gradient[:, :, None])[:, :, 0]
        trial = np.clip(params + step, bounds.low, bounds.high)
        trial_sse = _sse(y, hours, trial)
        better = trial_sse < current
        params = np.where(better[:, None], trial, params)
        current = np.where(better, trial_sse, current)
        damping = np.where(better, damping / 3.0, damping * 4.0)
    return params


def initial_guess(hours: FloatArray, hi: FloatArray, baseline: float, bounds: Bounds) -> FloatArray | None:
    span = max(float(np.max(hi)) - baseline, 0.05)
    best: tuple[float, FloatArray] | None = None
    for step in ASYMPTOTE_STEPS:
        asymptote = max(baseline - step * span, float(bounds.low[0]))
        excess = hi - asymptote
        positive = excess > 1e-3
        if positive.sum() < 3 or np.ptp(hours[positive]) <= 0:
            continue
        slope, intercept = np.polyfit(hours[positive], np.log(excess[positive]), 1, w=np.sqrt(excess[positive]))
        params = np.clip(np.array([asymptote, float(np.exp(intercept)), float(slope)]), bounds.low, bounds.high)
        error = float(_sse(hi[None, :], hours, params[None, :])[0])
        if best is None or error < best[0]:
            best = (error, params)
    return None if best is None else best[1]


def crossing(params: FloatArray, limit: float) -> FloatArray:
    asymptote, theta, beta = params[:, 0], params[:, 1], params[:, 2]
    with np.errstate(divide="ignore", invalid="ignore"):
        hours = np.log((limit - asymptote) / theta) / beta
    valid = (theta > 0) & (beta > 0) & (limit > asymptote)
    return np.asarray(np.where(valid, hours, np.inf), dtype=np.float64)


def block_resample(residuals: FloatArray, draws: int, rng: np.random.Generator) -> FloatArray:
    n = residuals.size
    block = max(3, round(n ** (1 / 3)))
    starts = rng.integers(0, max(1, n - block + 1), size=(draws, int(np.ceil(n / block))))
    index = (starts[:, :, None] + np.arange(block)[None, None, :]).reshape(draws, -1)[:, :n]
    return np.asarray(residuals[np.minimum(index, n - 1)], dtype=np.float64)


def thin(hours: FloatArray, hi: FloatArray) -> tuple[FloatArray, FloatArray]:
    """Average consecutive points so a long history costs no more than ``MAX_POINTS``."""
    if hours.size <= MAX_POINTS:
        return hours, hi
    groups = np.array_split(np.arange(hours.size), MAX_POINTS)
    return np.array([hours[g].mean() for g in groups]), np.array([hi[g].mean() for g in groups])


def estimate_rul(
    hours: FloatArray,
    hi: FloatArray,
    baseline: float,
    limit: float,
    *,
    min_points: int,
    min_r2: float,
    draws: int,
    horizon: float,
    seed: int,
) -> RulFit:
    if hours.size < min_points:
        return RulFit(INSUFFICIENT)
    now = float(hours[-1])
    hours, hi = thin(hours, hi)
    bounds = Bounds.around(baseline, hi)
    guess = initial_guess(hours, hi, baseline, bounds)
    if guess is None:
        return RulFit(NO_TREND)
    best = levenberg_marquardt(hours, hi[None, :], guess[None, :], bounds)
    fitted = curve(best, hours)[0]
    spread = float(np.sum((hi - hi.mean()) ** 2))
    r2 = 1.0 - float(np.sum((hi - fitted) ** 2)) / spread if spread > 0 else 0.0
    asymptote, theta, beta = (float(value) for value in best[0])
    if r2 < min_r2 or beta <= 2 * BETA_BOUNDS[0]:
        return RulFit(POOR_FIT, asymptote, theta, beta, r2)
    rng = np.random.default_rng(seed)
    replicates = fitted[None, :] + block_resample(hi - fitted, draws, rng)
    refitted = levenberg_marquardt(hours, replicates, np.repeat(best, draws, axis=0), bounds)
    samples = np.maximum(crossing(refitted, limit) - now, 0.0)
    p10, p50, p90 = (float(np.quantile(samples, q)) for q in (0.1, 0.5, 0.9))
    if not math.isfinite(p50) or p50 > horizon:
        return RulFit(BEYOND, asymptote, theta, beta, r2, p10, p50, p90, samples)
    reach = max(min(p90 if math.isfinite(p90) else horizon, horizon), 1.0) * 1.15
    band_hours = now + np.linspace(0.0, reach, BAND_POINTS)
    band = np.minimum(np.quantile(curve(refitted, band_hours), [0.1, 0.5, 0.9], axis=0).T, limit * 1.5)
    return RulFit(OK, asymptote, theta, beta, r2, p10, p50, p90, samples, band_hours, band)
