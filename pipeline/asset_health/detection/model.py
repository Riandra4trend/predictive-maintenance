"""One asset's learned normal: regimes, detectors and calibrated limits per regime, and the health baselines.

Everything is fitted on steady windows from healthy history only. The health indicator baselines (median
vibration per regime) and the redundancy and rest models for the sensor checks come from the same windows, so the
whole asset model is versioned and replaced as one unit.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..arrays import FloatArray, IntArray, robust_sd
from ..config import PipelineConfig
from ..contracts import SIGNAL_INDEX, Signal
from ..errors import InsufficientHistoryError
from ..features.extract import FEATURES
from ..quality.redundancy import RedundancyModel, fit_redundancy
from ..quality.rest import RestBaseline, fit_rest
from .calibration import HeldOut, RegimeCalibration, calibrate_asset, out_of_fold_scores
from .detectors import RegimeDetector, fit_detector
from .regimes import RegimeModel, fit_regimes

VIBRATION_MEAN = FEATURES.index("vibration_rms.mean")
VIBRATION_SIGNAL = SIGNAL_INDEX[Signal.VIBRATION]
LOAD_FEATURES = [FEATURES.index("motor_current.mean"), FEATURES.index("flow.mean")]


@dataclass
class AssetModel:
    asset_id: str
    version: int
    trained_from: float
    trained_to: float
    regimes: RegimeModel
    detectors: dict[int, RegimeDetector]
    calibration: dict[int, RegimeCalibration]
    vib_baseline: dict[int, float]
    hi_reference: float
    hi_sigma: float
    redundancy: RedundancyModel
    rest: RestBaseline
    training_windows: int

    def realized_alerts_per_day(self) -> float:
        return next(iter(self.calibration.values())).realized_alerts_per_day


def _health_baseline(
    features: FloatArray, bands: IntArray, baseline: dict[int, float], redundancy: RedundancyModel
) -> tuple[float, float]:
    """Typical healthy vibration and the spread of vibration around its load-expected value."""
    fit = redundancy.fits.get(VIBRATION_SIGNAL)
    vibration = features[:, VIBRATION_MEAN]
    if fit is not None:
        expected = np.polyval(fit.coefficients, features[:, LOAD_FEATURES[0]])
        return float(np.median(expected)), robust_sd(vibration - expected, floor=0.02)
    known = np.isin(bands, list(baseline))
    band_expected = np.array([baseline[int(code)] for code in bands[known]])
    counts = {band: int((bands == band).sum()) for band in baseline}
    return baseline[max(counts, key=lambda band: counts[band])], robust_sd(vibration[known] - band_expected, 0.02)


@dataclass(frozen=True)
class TrainingSet:
    features: FloatArray
    starts: FloatArray
    rest_rows: FloatArray


def fit_asset_model(
    asset_id: str, training: TrainingSet, noise_floor: FloatArray, config: PipelineConfig, version: int = 1
) -> AssetModel:
    complete = np.isfinite(training.features).all(axis=1)
    features, starts = training.features[complete], training.starts[complete]
    seed = config.seed + version
    regimes = fit_regimes(features[:, LOAD_FEATURES], config, seed)
    bands = regimes.assign(features[:, LOAD_FEATURES])
    detectors: dict[int, RegimeDetector] = {}
    held_out: dict[int, HeldOut] = {}
    baseline: dict[int, float] = {}
    for band in range(regimes.k):
        member = bands == band
        rows = features[member]
        if rows.shape[0] < config.regime_min_windows:
            continue
        detectors[band] = fit_detector(rows, config.forest_trees, config.pca_variance, seed + band)
        forest, pca = out_of_fold_scores(rows, config, seed + band)
        held_out[band] = HeldOut(starts[member], forest, pca)
        baseline[band] = float(np.median(rows[:, VIBRATION_MEAN]))
    if not detectors:
        raise InsufficientHistoryError("no regime holds enough steady windows", {"asset_id": asset_id})
    calibration: dict[int, RegimeCalibration] = calibrate_asset(held_out, config)
    redundancy = fit_redundancy(features)
    reference, sigma = _health_baseline(features, bands, baseline, redundancy)
    return AssetModel(
        asset_id=asset_id,
        version=version,
        trained_from=float(starts.min()),
        trained_to=float(starts.max()) + config.window_seconds,
        regimes=regimes,
        detectors=detectors,
        calibration=calibration,
        vib_baseline=baseline,
        hi_reference=reference,
        hi_sigma=sigma,
        redundancy=redundancy,
        rest=fit_rest(training.rest_rows, noise_floor),
        training_windows=int(features.shape[0]),
    )
