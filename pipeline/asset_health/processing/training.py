"""Learn an asset's model from a grid of healthy history."""

from __future__ import annotations

import numpy as np

from ..arrays import FloatArray
from ..config import PipelineConfig
from ..contracts import SIGNAL_INDEX, SIGNALS, AssetProfile, Signal
from ..detection.model import AssetModel, TrainingSet, fit_asset_model
from ..features.extract import FEATURES, WindowFeatures, extract
from ..features.grid import WindowGrid
from ..quality.rules import assess
from .sequence import STEADY, Sequencer, SequenceState

RISE = FEATURES.index("bearing_temp.rise")
TEMP = SIGNAL_INDEX[Signal.BEARING_TEMP]


def noise_floor(profile: AssetProfile) -> FloatArray:
    return np.array([profile.signals[signal].noise_floor for signal in SIGNALS])


def rest_rows(features: WindowFeatures, rows: np.ndarray) -> FloatArray:
    readings = features.means[rows].copy()
    readings[:, TEMP] = features.features[rows, RISE]
    return np.asarray(readings, dtype=np.float64)


def training_set(grid: WindowGrid, profile: AssetProfile, config: PipelineConfig) -> TrainingSet:
    quality = assess(grid, profile, config)
    features = extract(quality, grid, profile, config.load_step_flow, config.load_step_current)
    sequence = Sequencer(profile, config).run(quality, features, SequenceState())
    steady = (sequence.regime == STEADY) & ~sequence.masked.any(axis=1)
    return TrainingSet(
        features=features.features[steady],
        starts=grid.starts[steady],
        rest_rows=rest_rows(features, np.flatnonzero(sequence.settled_rest)),
    )


def train(profile: AssetProfile, grid: WindowGrid, config: PipelineConfig, version: int = 1) -> AssetModel:
    return fit_asset_model(profile.asset_id, training_set(grid, profile, config), noise_floor(profile), config, version)
