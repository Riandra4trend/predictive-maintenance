"""Operating regimes: stopped and transient windows by rule, steady load bands learned per asset.

Steady windows are clustered on their load features (motor current and flow as fractions of rated) with k-means.
k runs from 1 to 3 and is chosen by silhouette; a band must hold enough windows to learn a baseline from, and bands
are numbered from the lowest load up, so the labels mean the same thing from one fit to the next. Each band keeps
the load range it was trained on (a small margin around its 0.5 to 99.5 percent range); a steady window outside
every band's range is a novel operating point and is not scored, because no normal has been learned for it.
Scoring it against the nearest band would read a new production rate as a fault.
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass

import numpy as np
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score

from ..arrays import FloatArray, IntArray
from ..config import PipelineConfig
from ..errors import InsufficientHistoryError

STOPPED, TRANSIENT, SETTLING, NOVEL, LOW_COVERAGE = -1, -2, -3, -4, -5
REGIME_NAMES: dict[int, str] = {
    STOPPED: "stopped",
    TRANSIENT: "transient",
    SETTLING: "settling",
    NOVEL: "novel",
    LOW_COVERAGE: "low_coverage",
}
SCALE_FLOOR = 0.02
SILHOUETTE_SAMPLE = 1500
RANGE_QUANTILES = (0.005, 0.995)
RANGE_MARGIN = 0.04


def regime_name(code: int) -> str:
    return REGIME_NAMES.get(code, f"band_{code + 1}")


@dataclass(frozen=True)
class RegimeModel:
    mean: FloatArray
    scale: FloatArray
    centroids: FloatArray
    low: FloatArray
    high: FloatArray
    silhouette: float

    @property
    def k(self) -> int:
        return int(self.centroids.shape[0])

    def centroid_load(self) -> FloatArray:
        return np.asarray(self.centroids * self.scale + self.mean, dtype=np.float64)

    def assign(self, load: FloatArray) -> IntArray:
        z = (load - self.mean) / self.scale
        available = np.isfinite(z)
        gaps = np.where(available[:, None, :], z[:, None, :] - self.centroids[None, :, :], 0.0)
        squared = (gaps**2).sum(axis=2)
        with np.errstate(invalid="ignore"):
            within = (load[:, None, :] >= self.low[None, :, :]) & (load[:, None, :] <= self.high[None, :, :])
        inside = np.where(available[:, None, :], within, True).all(axis=2) & available.any(axis=1)[:, None]
        nearest = np.argmin(np.where(inside, squared, np.inf), axis=1)
        return np.asarray(np.where(inside.any(axis=1), nearest, NOVEL), dtype=np.int64)


def _kmeans(z: FloatArray, k: int, seed: int) -> tuple[FloatArray, IntArray]:
    fitted = KMeans(n_clusters=k, n_init=10, random_state=seed).fit(z)
    return np.asarray(fitted.cluster_centers_, dtype=np.float64), np.asarray(fitted.labels_, dtype=np.int64)


def _canonical(centroids: FloatArray, labels: IntArray) -> tuple[FloatArray, IntArray]:
    order = np.lexsort((centroids[:, 1], centroids[:, 0]))
    relabel = np.empty_like(order)
    relabel[order] = np.arange(order.size)
    return centroids[order], relabel[labels]


def _choose(z: FloatArray, config: PipelineConfig, seed: int) -> tuple[FloatArray, IntArray, float]:
    smallest = max(config.regime_min_windows, int(config.regime_min_share * z.shape[0]))
    best_centroids, best_labels = _kmeans(z, 1, seed)
    best_score = 0.0
    for k in range(2, config.regime_max_k + 1):
        if z.shape[0] < k * smallest:
            break
        centroids, labels = _kmeans(z, k, seed)
        if np.bincount(labels, minlength=k).min() < smallest:
            continue
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            score = float(
                silhouette_score(z, labels, sample_size=min(SILHOUETTE_SAMPLE, z.shape[0]), random_state=seed)
            )
        if score >= config.regime_min_silhouette and score > best_score:
            best_centroids, best_labels, best_score = centroids, labels, score
    return best_centroids, best_labels, best_score


def fit_regimes(load: FloatArray, config: PipelineConfig, seed: int) -> RegimeModel:
    complete = load[np.isfinite(load).all(axis=1)]
    if complete.shape[0] < config.regime_min_windows:
        raise InsufficientHistoryError(
            "too few steady windows to learn operating regimes", {"steady_windows": int(complete.shape[0])}
        )
    mean = complete.mean(axis=0)
    scale = np.maximum(complete.std(axis=0), SCALE_FLOOR)
    z = (complete - mean) / scale
    centroids, labels, score = _choose(z, config, seed)
    centroids, labels = _canonical(centroids, labels)
    low = (
        np.array(
            [np.quantile(complete[labels == band], RANGE_QUANTILES[0], axis=0) for band in range(centroids.shape[0])]
        )
        - RANGE_MARGIN
    )
    high = (
        np.array(
            [np.quantile(complete[labels == band], RANGE_QUANTILES[1], axis=0) for band in range(centroids.shape[0])]
        )
        + RANGE_MARGIN
    )
    return RegimeModel(mean=mean, scale=scale, centroids=centroids, low=low, high=high, silhouette=score)
