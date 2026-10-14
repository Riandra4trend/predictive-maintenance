"""Score windows against their regime's detectors and explain each score by signal.

Each detector's score becomes an index that is 0 at the median healthy score and 1 at its alert limit; the window's
anomaly index is the larger of the two. The explanation follows the detector that fired: when the PCA monitor
dominates, a signal's contribution is its share of the monitor's per-feature decomposition (squared residuals for
broken relationships, score-space shares for moves along a normal direction); when the forest dominates, it is
its share of the squared standardised deviation from the regime's normal. Masked signals have their features
removed first, so they cannot contribute.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..arrays import BoolArray, FloatArray, Int8Array, IntArray
from ..contracts import SIGNALS
from ..features.extract import FEATURE_SIGNAL
from .model import AssetModel

UNEXPLAINED, LEVEL, RELATIONSHIP = 0, 1, 2


@dataclass(frozen=True)
class WindowScores:
    forest_index: FloatArray
    pca_index: FloatArray
    anomaly_index: FloatArray
    contributions: FloatArray
    explained_by: Int8Array


def without_masked(features: FloatArray, masked: BoolArray) -> FloatArray:
    out = features.copy()
    out[masked[:, FEATURE_SIGNAL]] = np.nan
    return out


def _by_signal(per_feature: FloatArray) -> FloatArray:
    totals = np.zeros((per_feature.shape[0], len(SIGNALS)))
    for feature, signal in enumerate(FEATURE_SIGNAL):
        totals[:, signal] += np.nan_to_num(per_feature[:, feature], nan=0.0)
    sums = totals.sum(axis=1, keepdims=True)
    return np.asarray(np.divide(totals, sums, out=np.zeros_like(totals), where=sums > 0), dtype=np.float64)


def score_windows(model: AssetModel, features: FloatArray, regime: IntArray, masked: BoolArray) -> WindowScores:
    n = features.shape[0]
    forest_index, pca_index = np.full(n, np.nan), np.full(n, np.nan)
    contributions = np.full((n, len(SIGNALS)), np.nan)
    explained = np.zeros(n, dtype=np.int8)
    visible = without_masked(features, masked)
    for band, detector in model.detectors.items():
        rows = np.flatnonzero(regime == band)
        if rows.size == 0:
            continue
        calibration = model.calibration[band]
        z = detector.standardize(visible[rows])
        forest = calibration.forest.index(detector.forest_score(z))
        reconstruction = detector.reconstruction(z)
        pca = calibration.pca.index(reconstruction.score)
        forest_index[rows], pca_index[rows] = forest, pca
        relationship = np.nan_to_num(pca, nan=-np.inf) >= forest
        deviation = np.where(np.isfinite(z), z**2, np.nan)
        contributions[rows] = np.where(
            relationship[:, None], _by_signal(reconstruction.contributions), _by_signal(deviation)
        )
        explained[rows] = np.where(relationship, RELATIONSHIP, LEVEL)
    anomaly = np.fmax(forest_index, pca_index)
    return WindowScores(forest_index, pca_index, anomaly, contributions, explained)
