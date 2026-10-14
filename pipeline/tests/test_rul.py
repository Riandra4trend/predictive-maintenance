from __future__ import annotations

import math

import numpy as np
import pytest
from asset_health.evaluation.rul_metrics import RulPoint, prognostic_horizon, rul_metrics
from asset_health.rul.exponential import BEYOND, INSUFFICIENT, OK, POOR_FIT, crossing, estimate_rul
from asset_health.rul.health_index import Cusum

SETTINGS = {"min_points": 12, "min_r2": 0.6, "draws": 200, "horizon": 5000.0, "seed": 3}


def _curve(hours: np.ndarray, asymptote: float, theta: float, beta: float) -> np.ndarray:
    return asymptote + theta * np.exp(beta * hours)


def test_the_fit_recovers_a_known_curve_and_its_remaining_life():
    rng = np.random.default_rng(50)
    hours = np.arange(0.0, 200.0, 0.5)
    truth = crossing(np.array([[1.7, 0.25, 0.011]]), 7.1)[0] - hours[-1]
    hi = _curve(hours, 1.7, 0.25, 0.011) + rng.normal(0, 0.05, hours.size)
    fit = estimate_rul(hours, hi, baseline=1.9, limit=7.1, **SETTINGS)
    assert fit.status == OK
    assert fit.p50 == pytest.approx(truth, rel=0.1)
    assert fit.p10 <= fit.p50 <= fit.p90
    assert fit.band.shape == (40, 3)


def test_the_bootstrap_range_usually_covers_the_truth():
    covered = []
    for seed in range(12):
        rng = np.random.default_rng(100 + seed)
        hours = np.arange(0.0, 160.0, 0.5)
        noise = np.convolve(rng.normal(0, 0.08, hours.size + 4), np.ones(5) / 5, mode="valid")
        hi = _curve(hours, 1.8, 0.2, 0.012) + noise
        fit = estimate_rul(hours, hi, baseline=1.9, limit=7.1, **{**SETTINGS, "seed": seed})
        truth = crossing(np.array([[1.8, 0.2, 0.012]]), 7.1)[0] - hours[-1]
        covered.append(fit.p10 - 3.0 <= truth <= fit.p90 + 3.0)
    assert np.mean(covered) >= 0.75


def test_flat_short_or_distant_trends_give_no_estimate():
    rng = np.random.default_rng(51)
    hours = np.arange(0.0, 100.0, 0.5)
    flat = 1.9 + rng.normal(0, 0.1, hours.size)
    assert estimate_rul(hours, flat, 1.9, 7.1, **SETTINGS).status in (POOR_FIT, BEYOND)
    assert estimate_rul(hours[:5], flat[:5], 1.9, 7.1, **SETTINGS).status == INSUFFICIENT
    slow = _curve(hours, 1.9, 0.05, 0.0005) + rng.normal(0, 0.002, hours.size)
    assert estimate_rul(hours, slow, 1.9, 7.1, **SETTINGS).status in (BEYOND, POOR_FIT)


def test_cusum_marks_the_onset_at_the_last_quiet_window():
    cusum = Cusum(drift=1.0, limit=15.0)
    onset = None
    for step in range(60):
        z = 0.2 if step < 30 else 4.0
        onset = cusum.update(float(step), z)
    assert onset == 29.0
    for step in range(60, 90):
        cusum.update(float(step), -3.0)
    assert cusum.onset is None


def test_prognostic_horizon_uses_a_band_of_alpha_times_total_life():
    life = 200.0
    points = [
        RulPoint("a", true, life, 0.0, estimate, 0.0)
        for true, estimate in ((180, 120), (150, 140), (120, 115), (90, 95), (60, 58), (30, 31))
    ]
    assert prognostic_horizon(points, alpha=0.1) == 150.0
    metrics = rul_metrics(points, 1, {"a": life})
    assert metrics.rmse_hours == pytest.approx(math.sqrt(np.mean([60**2, 10**2, 5**2, 5**2, 2**2, 1**2])))
    assert metrics.mean_horizon_share == pytest.approx(0.75)
