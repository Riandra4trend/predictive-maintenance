from __future__ import annotations

import numpy as np
from asset_health.detection.regimes import NOVEL, fit_regimes
from pipe_helpers import CONFIG
from sklearn.metrics import adjusted_rand_score


def _loads(rng: np.random.Generator, levels: tuple[float, ...], n: int = 600) -> np.ndarray:
    level = rng.choice(levels, n)
    current = 0.55 + 0.45 * level + rng.normal(0, 0.01, n)
    flow = level + rng.normal(0, 0.012, n)
    return np.column_stack([current, flow])


def test_three_load_levels_give_three_bands_numbered_from_the_lowest():
    rng = np.random.default_rng(20)
    loads = _loads(rng, (0.7, 0.85, 1.0))
    model = fit_regimes(loads, CONFIG, seed=1)
    assert model.k == 3
    centres = model.centroid_load()
    assert np.all(np.diff(centres[:, 1]) > 0)
    assert model.assign(np.array([[0.55 + 0.45 * 0.7, 0.7]]))[0] == 0
    assert model.assign(np.array([[0.55 + 0.45 * 1.0, 1.0]]))[0] == 2


def test_clustering_is_stable_across_seeds_and_resamples():
    rng = np.random.default_rng(21)
    loads = _loads(rng, (0.68, 0.8, 0.9, 1.0), n=900)
    first = fit_regimes(loads, CONFIG, seed=1)
    resample = loads[rng.choice(loads.shape[0], loads.shape[0], replace=True)]
    second = fit_regimes(resample, CONFIG, seed=99)
    assert first.k == second.k
    agreement = adjusted_rand_score(first.assign(loads), second.assign(loads))
    assert agreement > 0.95
    np.testing.assert_allclose(first.centroid_load(), second.centroid_load(), atol=0.02)


def test_one_steady_load_is_one_band():
    rng = np.random.default_rng(22)
    model = fit_regimes(_loads(rng, (0.85,)), CONFIG, seed=1)
    assert model.k == 1


def test_a_load_outside_every_learned_band_is_novel():
    rng = np.random.default_rng(23)
    model = fit_regimes(_loads(rng, (0.7, 0.85)), CONFIG, seed=1)
    unseen = np.array([[0.55 + 0.45 * 1.0, 1.0], [0.55 + 0.45 * 0.775, 0.775]])
    assert (model.assign(unseen) == NOVEL).all()


def test_a_masked_load_feature_still_assigns_from_the_other():
    rng = np.random.default_rng(24)
    model = fit_regimes(_loads(rng, (0.7, 1.0)), CONFIG, seed=1)
    assert model.assign(np.array([[np.nan, 1.0]]))[0] == 1
    assert model.assign(np.array([[np.nan, np.nan]]))[0] == NOVEL
