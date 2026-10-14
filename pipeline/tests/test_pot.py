from __future__ import annotations

import math

import numpy as np
import pytest
from asset_health.detection.pot import EMPIRICAL, decluster_peaks, episode_rate, pot_threshold
from scipy.stats import genpareto


def test_exponential_tail_recovers_the_true_quantile():
    rng = np.random.default_rng(30)
    scores = rng.exponential(1.0, 20_000)
    target = 1e-4
    threshold = pot_threshold(scores, target, initial_quantile=0.9, run_length=1)
    assert threshold.level == pytest.approx(-math.log(target), rel=0.12)
    assert threshold.level > np.quantile(scores, 0.999)


def test_heavy_tail_recovers_the_true_quantile():
    rng = np.random.default_rng(31)
    scores = genpareto.rvs(0.2, size=20_000, random_state=rng)
    target = 1e-3
    truth = genpareto.ppf(1 - target, 0.2)
    threshold = pot_threshold(scores, target, initial_quantile=0.9, run_length=1)
    assert threshold.level == pytest.approx(truth, rel=0.15)
    assert 0.0 < threshold.shape <= 0.25


def test_declustering_counts_a_run_of_exceedances_once():
    scores = np.array([0, 5, 6, 0, 7, 0, 0, 0, 9, 0, 0, 0], dtype=float)
    peaks = decluster_peaks(scores, 1.0, run_length=3)
    np.testing.assert_array_equal(peaks, [7.0, 9.0])


def test_a_lower_target_rate_gives_a_higher_limit():
    rng = np.random.default_rng(32)
    scores = rng.gamma(2.0, 1.0, 5000)
    limits = [pot_threshold(scores, rate).level for rate in (1e-2, 1e-3, 1e-4)]
    assert limits[0] < limits[1] < limits[2]


def test_a_bounded_score_never_gets_a_heavy_tail():
    rng = np.random.default_rng(33)
    scores = rng.beta(8, 10, 3000)
    threshold = pot_threshold(scores, 1e-4, bounded=True)
    assert threshold.shape <= 0.0
    assert threshold.level < 1.0


def test_too_few_peaks_falls_back_and_says_so():
    threshold = pot_threshold(np.array([1.0, 2.0, 3.0, 2.0, 1.0, 2.0]), 1e-3)
    assert threshold.method == EMPIRICAL
    assert threshold.level > 3.0


def test_the_realised_episode_rate_stays_near_the_target_on_fresh_data():
    rng = np.random.default_rng(34)
    calibration = rng.exponential(1.0, 30_000)
    fresh = rng.exponential(1.0, 300_000)
    threshold = pot_threshold(calibration, 1e-4, run_length=1)
    assert episode_rate(fresh, threshold.level, run_length=1) == pytest.approx(1e-4, rel=0.6)
