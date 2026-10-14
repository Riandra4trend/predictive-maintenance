"""Two detectors per asset and steady regime, on robustly standardised window features.

* Isolation Forest flags windows that are rare in feature space, several features at once
* The PCA monitor combines the squared prediction error (SPE: the signals break their usual relationships) with
  Hotelling's T-squared (the signals move together, but further along a normal direction than healthy history
  ever went), each divided by its healthy median. A forest has to happen to split on the one feature that moved,
  so a large shift in a single signal can slip past it; T-squared does not miss it

The monitor decomposes by feature: the SPE part into each feature's squared residual, the T-squared part into each
feature's share of the scores' weighted length, clipped at zero. When the quality layer masks a sensor, its
features are missing. The forest sees them filled with what the PCA model expects given the observed features
(a regime median would contradict the other signals and look like an anomaly), and the PCA monitor is refitted
on the observed features of the same healthy history (cached per mask pattern), because solving the full model's
scores from a subset of its features inflates T-squared and would turn a dead sensor into a machine alert.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from sklearn.decomposition import PCA
from sklearn.ensemble import IsolationForest

from ..arrays import FloatArray

SCALE_FLOOR_RELATIVE = 0.005
SCALE_FLOOR_ABSOLUTE = 1e-6
STATISTIC_FLOOR = 1e-9
MIN_MONITORED_FEATURES = 4


@dataclass(frozen=True)
class Reconstruction:
    score: FloatArray
    spe: FloatArray
    t2: FloatArray
    contributions: FloatArray


@dataclass(frozen=True)
class PcaMonitor:
    mean: FloatArray
    components: FloatArray
    variances: FloatArray
    spe_scale: float
    t2_scale: float

    def statistics(self, z: FloatArray) -> tuple[FloatArray, FloatArray, FloatArray]:
        centred = z - self.mean
        scores = centred @ self.components.T
        residual = centred - scores @ self.components
        weighted = (scores / self.variances) @ self.components
        spe = (residual**2).sum(axis=1)
        t2 = (scores**2 / self.variances).sum(axis=1)
        parts = residual**2 / self.spe_scale + np.maximum(centred * weighted, 0.0) / self.t2_scale
        return spe, t2, parts


def fit_monitor(z: FloatArray, variance: float) -> PcaMonitor:
    pca = PCA(n_components=variance, svd_solver="full").fit(z)
    kept = max(1, min(int(pca.n_components_), z.shape[1] - 2, z.shape[0] - 1))
    unscaled = PcaMonitor(
        mean=np.asarray(pca.mean_, dtype=np.float64),
        components=np.asarray(pca.components_[:kept], dtype=np.float64),
        variances=np.maximum(np.asarray(pca.explained_variance_[:kept], dtype=np.float64), STATISTIC_FLOOR),
        spe_scale=1.0,
        t2_scale=1.0,
    )
    spe, t2, _ = unscaled.statistics(z)
    return PcaMonitor(
        unscaled.mean,
        unscaled.components,
        unscaled.variances,
        max(float(np.median(spe)), STATISTIC_FLOOR),
        max(float(np.median(t2)), STATISTIC_FLOOR),
    )


@dataclass
class RegimeDetector:
    center: FloatArray
    scale: FloatArray
    forest: IsolationForest
    training: FloatArray
    variance: float
    monitors: dict[tuple[int, ...], PcaMonitor] = field(default_factory=dict)

    def standardize(self, features: FloatArray) -> FloatArray:
        return np.asarray((features - self.center) / self.scale, dtype=np.float64)

    def fill_missing(self, z: FloatArray) -> FloatArray:
        """Replace missing features by what the full PCA model expects given the observed ones."""
        filled = z.copy()
        full = self.monitor(tuple(range(z.shape[1])))
        missing = ~np.isfinite(z)
        if full is None or not missing.any():
            return np.where(missing, 0.0, filled)
        patterns, inverse = np.unique(missing, axis=0, return_inverse=True)
        for index, pattern in enumerate(patterns):
            if not pattern.any():
                continue
            rows = np.flatnonzero(inverse.reshape(-1) == index)
            seen, gone = np.flatnonzero(~pattern), np.flatnonzero(pattern)
            scores = (z[np.ix_(rows, seen)] - full.mean[seen]) @ np.linalg.pinv(full.components[:, seen])
            filled[np.ix_(rows, gone)] = full.mean[gone] + scores @ full.components[:, gone]
        return np.where(np.isfinite(filled), filled, 0.0)

    def forest_score(self, z: FloatArray) -> FloatArray:
        return np.asarray(-self.forest.score_samples(self.fill_missing(z)), dtype=np.float64)

    def monitor(self, columns: tuple[int, ...]) -> PcaMonitor | None:
        if len(columns) < MIN_MONITORED_FEATURES:
            return None
        if columns not in self.monitors:
            self.monitors[columns] = fit_monitor(self.training[:, list(columns)], self.variance)
        return self.monitors[columns]

    def reconstruction(self, z: FloatArray) -> Reconstruction:
        n, d = z.shape
        spe, t2 = np.full(n, np.nan), np.full(n, np.nan)
        score = np.full(n, np.nan)
        contributions = np.full((n, d), np.nan)
        observed = np.isfinite(z)
        patterns, inverse = np.unique(observed, axis=0, return_inverse=True)
        for index, pattern in enumerate(patterns):
            columns = tuple(int(c) for c in np.flatnonzero(pattern))
            monitor = self.monitor(columns)
            if monitor is None:
                continue
            rows = np.flatnonzero(inverse.reshape(-1) == index)
            part_spe, part_t2, parts = monitor.statistics(z[np.ix_(rows, list(columns))])
            spe[rows], t2[rows] = part_spe, part_t2
            score[rows] = part_spe / monitor.spe_scale + part_t2 / monitor.t2_scale
            contributions[np.ix_(rows, list(columns))] = parts
        return Reconstruction(score, spe, t2, contributions)


def fit_detector(features: FloatArray, trees: int, variance: float, seed: int) -> RegimeDetector:
    complete = features[np.isfinite(features).all(axis=1)]
    center = np.median(complete, axis=0)
    q75, q25 = np.percentile(complete, [75, 25], axis=0)
    floor = np.maximum(SCALE_FLOOR_RELATIVE * np.abs(center), SCALE_FLOOR_ABSOLUTE)
    scale = np.maximum((q75 - q25) / 1.349, floor)
    z = (complete - center) / scale
    detector = RegimeDetector(
        center=center,
        scale=scale,
        forest=IsolationForest(n_estimators=trees, random_state=seed).fit(z),
        training=np.asarray(z, dtype=np.float64),
        variance=variance,
    )
    detector.monitor(tuple(range(z.shape[1])))
    return detector
