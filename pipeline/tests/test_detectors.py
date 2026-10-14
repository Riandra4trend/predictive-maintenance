from __future__ import annotations

import numpy as np
from asset_health.detection.calibration import contiguous_folds, openings
from asset_health.detection.detectors import fit_detector
from asset_health.features.extract import FEATURE_SIGNAL


def _healthy(rng: np.random.Generator, n: int) -> np.ndarray:
    load = rng.normal(0.0, 1.0, n)
    columns = [
        load + rng.normal(0, 0.3, n) * scale for scale in (1.0, 0.6, 0.8, 1.2, 0.5, 1.0, 0.4, 0.9, 0.7, 1.1, 0.3)
    ]
    return np.column_stack(columns) * np.arange(1, 12) + 10.0


def test_the_pca_monitor_flags_one_broken_relationship():
    rng = np.random.default_rng(40)
    detector = fit_detector(_healthy(rng, 400), trees=100, variance=0.95, seed=1)
    fresh = _healthy(rng, 200)
    broken = fresh[:20].copy()
    broken[:, 3] += 6.0 * 4.0
    z_fresh, z_broken = detector.standardize(fresh), detector.standardize(broken)
    assert detector.reconstruction(z_broken).score.min() > np.quantile(detector.reconstruction(z_fresh).score, 0.95)
    assert np.median(detector.forest_score(z_broken)) > np.median(detector.forest_score(z_fresh))


def test_the_forest_flags_several_features_leaving_their_range_together():
    rng = np.random.default_rng(44)
    detector = fit_detector(_healthy(rng, 400), trees=100, variance=0.95, seed=1)
    fresh = _healthy(rng, 200)
    unusual = fresh[:20].copy()
    unusual[:, [1, 4, 6, 9]] += np.array([2.0, 5.0, 7.0, 10.0]) * 6.0
    forest_fresh = detector.forest_score(detector.standardize(fresh))
    forest_unusual = detector.forest_score(detector.standardize(unusual))
    assert np.median(forest_unusual) > np.quantile(forest_fresh, 0.99)


def test_a_shift_along_a_normal_direction_is_caught_by_t_squared():
    rng = np.random.default_rng(41)
    detector = fit_detector(_healthy(rng, 400), trees=100, variance=0.95, seed=1)
    fresh = _healthy(rng, 200)
    shifted = fresh[:20] + 8.0 * np.arange(1, 12)
    healthy = detector.reconstruction(detector.standardize(fresh))
    moved = detector.reconstruction(detector.standardize(shifted))
    assert np.median(moved.t2) > 10 * np.median(healthy.t2)
    assert moved.score.min() > np.quantile(healthy.score, 0.99)


def test_contributions_point_at_the_feature_that_moved():
    rng = np.random.default_rng(42)
    detector = fit_detector(_healthy(rng, 400), trees=100, variance=0.95, seed=1)
    broken = _healthy(rng, 30)
    broken[:, 7] += 50.0
    contributions = detector.reconstruction(detector.standardize(broken)).contributions
    assert (np.argmax(contributions, axis=1) == 7).mean() > 0.9
    assert FEATURE_SIGNAL[7] == 3


def test_a_masked_feature_neither_raises_nor_hides_the_score():
    rng = np.random.default_rng(43)
    detector = fit_detector(_healthy(rng, 400), trees=100, variance=0.95, seed=1)
    fresh = detector.standardize(_healthy(rng, 300))
    masked = fresh.copy()
    masked[:, [7, 8]] = np.nan
    full, partial = detector.reconstruction(fresh).score, detector.reconstruction(masked).score
    assert abs(np.median(partial) - np.median(full)) < 0.5 * np.median(full)
    assert np.isnan(detector.reconstruction(masked).contributions[:, [7, 8]]).all()
    assert len(detector.monitors) == 2


def test_folds_are_contiguous_and_cover_every_window_once():
    folds = contiguous_folds(10, 3)
    held_out = np.concatenate([test for _, test in folds])
    np.testing.assert_array_equal(np.sort(held_out), np.arange(10))
    for train, test in folds:
        assert np.all(np.diff(test) == 1)
        assert not set(train) & set(test)


def test_the_opening_rule_needs_consecutive_windows_and_hysteresis():
    assert openings(np.array([1.2, 0.5, 1.2, 0.5, 1.2]), 2, 0.8, 4) == 0
    assert openings(np.array([1.2, 1.3, 0.9, 1.1, 0.9, 1.2, 0.7, 0.7, 0.7, 0.7, 1.2, 1.3]), 2, 0.8, 4) == 2
