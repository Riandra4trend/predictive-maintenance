"""Calibrate an asset's alert limits on out-of-fold scores, pooled across its regimes.

A model scores its own training windows lower than new ones, so limits set on in-sample scores would be too low.
Each regime's healthy history is cut into contiguous folds in time; each fold is scored by detectors fitted on the
others. A regime holds only days of steady running, too few independent tail events for an extreme value fit on
its own, so each regime's held-out scores are put on a common scale (centred on their median, divided by their
robust spread), pooled in time order across the asset's regimes, and fitted once; the pooled limit is then mapped
back to every regime on that regime's own scale. The false-alert target is split evenly between the two
detectors, so running both cannot exceed it, and replaying the opening rule (several consecutive windows above
the limit) on the held-out scores measures the alert rate the full rule actually reaches.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from ..arrays import FloatArray
from ..config import PipelineConfig
from .detectors import fit_detector
from .pot import PotThreshold, pot_threshold

SPREAD_FLOOR = 1e-9


@dataclass(frozen=True)
class RegimeCalibration:
    forest: PotThreshold
    pca: PotThreshold
    windows: int
    realized_alerts_per_day: float
    target_alerts_per_day: float


@dataclass(frozen=True)
class HeldOut:
    starts: FloatArray
    forest: FloatArray
    pca: FloatArray


def contiguous_folds(n: int, folds: int) -> list[tuple[np.ndarray, np.ndarray]]:
    edges = np.linspace(0, n, folds + 1).astype(int)
    everything = np.arange(n)
    return [
        (np.concatenate([everything[: edges[i]], everything[edges[i + 1] :]]), everything[edges[i] : edges[i + 1]])
        for i in range(folds)
    ]


def out_of_fold_scores(features: FloatArray, config: PipelineConfig, seed: int) -> tuple[FloatArray, FloatArray]:
    n = features.shape[0]
    forest = np.full(n, np.nan)
    pca = np.full(n, np.nan)
    for fold, (train, test) in enumerate(contiguous_folds(n, config.folds)):
        detector = fit_detector(features[train], config.forest_trees, config.pca_variance, seed + fold)
        z = detector.standardize(features[test])
        forest[test] = detector.forest_score(z)
        pca[test] = detector.reconstruction(z).score
    return forest, pca


def openings(index: FloatArray, open_after: int, clear_level: float, clear_after: int) -> int:
    """How many alerts the hysteresis rule would open on a sequence of anomaly indices."""
    opened, above, below, active = 0, 0, 0, False
    for value in index:
        if not np.isfinite(value):
            continue
        if active:
            below = below + 1 if value < clear_level else 0
            if below >= clear_after:
                active, above, below = False, 0, 0
            continue
        above = above + 1 if value >= 1.0 else 0
        if above >= open_after:
            opened, active, below = opened + 1, True, 0
    return opened


def _scale(scores: FloatArray) -> tuple[float, float]:
    finite = scores[np.isfinite(scores)]
    q75, q50, q25 = np.percentile(finite, [75, 50, 25])
    return float(q50), max(float(q75 - q25) / 1.349, SPREAD_FLOOR)


def _rescale(pooled: PotThreshold, centre: float, spread: float) -> PotThreshold:
    return replace(
        pooled,
        level=centre + pooled.level * spread,
        initial=centre + pooled.initial * spread,
        scale=pooled.scale * spread,
        median=centre,
    )


def calibrate_asset(held_out: dict[int, HeldOut], config: PipelineConfig) -> dict[int, RegimeCalibration]:
    target = config.false_alerts_per_asset_day / config.windows_per_day / 2.0
    settings = (config.pot_initial_quantile, config.pot_run_length, config.pot_min_peaks)
    scales = {band: (_scale(part.forest), _scale(part.pca)) for band, part in held_out.items()}
    starts = np.concatenate([part.starts for part in held_out.values()])
    order = np.argsort(starts, kind="stable")
    pooled_forest = np.concatenate([(part.forest - scales[b][0][0]) / scales[b][0][1] for b, part in held_out.items()])
    pooled_pca = np.concatenate([(part.pca - scales[b][1][0]) / scales[b][1][1] for b, part in held_out.items()])
    forest = pot_threshold(pooled_forest[order], target, *settings, bounded=True)
    pca = pot_threshold(pooled_pca[order], target, *settings)
    combined = np.fmax(forest.index(pooled_forest[order]), pca.index(pooled_pca[order]))
    opened = openings(combined, config.open_after, config.clear_level, config.clear_after)
    days = starts.size / config.windows_per_day
    realized = opened / days if days > 0 else 0.0
    return {
        band: RegimeCalibration(
            forest=_rescale(forest, *scales[band][0]),
            pca=_rescale(pca, *scales[band][1]),
            windows=int(part.starts.size),
            realized_alerts_per_day=realized,
            target_alerts_per_day=config.false_alerts_per_asset_day,
        )
        for band, part in held_out.items()
    }
