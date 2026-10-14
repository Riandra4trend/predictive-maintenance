"""Window features for the anomaly models, plus the per-window summaries the dashboard and storage need.

Temperature enters as its rise over ambient and its slope within the window, so a hot afternoon is not mistaken
for a hot bearing. Current and flow are divided by their rated values, so one feature scale fits every asset.
The ``.std`` features are the scatter around each window's own straight-line trend, so a slow load ramp (a fan
speeding up as the morning warms) does not read as noise, while genuine noise such as cavitation still does.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..arrays import BoolArray, FloatArray, IntArray, nanmean, nanpercentile
from ..contracts import SIGNAL_INDEX, SIGNALS, AssetProfile, Signal
from ..quality.rules import WindowQuality
from .grid import WindowGrid

FEATURES: tuple[str, ...] = (
    "vibration_rms.mean",
    "vibration_rms.std",
    "vibration_rms.p90",
    "bearing_temp.rise",
    "bearing_temp.slope",
    "motor_current.mean",
    "motor_current.std",
    "discharge_pressure.mean",
    "discharge_pressure.std",
    "flow.mean",
    "flow.std",
)
FEATURE_SIGNAL: IntArray = np.array([SIGNAL_INDEX[Signal(name.split(".")[0])] for name in FEATURES], dtype=np.int64)
EDGE_SAMPLES = 6

VIB, TEMP, CURRENT, PRESSURE, FLOW = (SIGNAL_INDEX[signal] for signal in SIGNALS)


@dataclass(frozen=True)
class WindowFeatures:
    features: FloatArray
    means: FloatArray
    ambient: FloatArray
    load: FloatArray
    load_step: BoolArray


def _trend(values: FloatArray, sample_seconds: int) -> tuple[FloatArray, FloatArray]:
    """Least-squares slope per hour and the scatter around that line, per row, ignoring missing samples."""
    hours = np.arange(values.shape[1], dtype=np.float64) * sample_seconds / 3600.0
    valid = np.isfinite(values)
    count = valid.sum(axis=1)
    x_mean = np.where(valid, hours[None, :], 0.0).sum(axis=1) / np.maximum(count, 1)
    y = np.where(valid, values, 0.0)
    y_mean = y.sum(axis=1) / np.maximum(count, 1)
    dx = np.where(valid, hours[None, :] - x_mean[:, None], 0.0)
    denominator = (dx * dx).sum(axis=1)
    slope = np.divide(
        (dx * (y - y_mean[:, None])).sum(axis=1), denominator, out=np.zeros(values.shape[0]), where=denominator > 0
    )
    residual = np.where(valid, y - y_mean[:, None] - slope[:, None] * dx, 0.0)
    scatter = np.sqrt((residual**2).sum(axis=1) / np.maximum(count - 2, 1))
    enough = count >= 5
    return np.where(enough, slope, np.nan), np.where(enough, scatter, np.nan)


def _edge_change(values: FloatArray) -> FloatArray:
    head = nanmean(values[:, :EDGE_SAMPLES], axis=1)
    tail = nanmean(values[:, -EDGE_SAMPLES:], axis=1)
    return np.asarray(np.abs(tail - head), dtype=np.float64)


def extract(
    quality: WindowQuality,
    grid: WindowGrid,
    profile: AssetProfile,
    load_step_flow: float,
    load_step_current: float,
) -> WindowFeatures:
    clean = quality.clean
    current = clean[:, CURRENT, :] / profile.rated_current
    flow = clean[:, FLOW, :] / profile.rated_flow
    ambient = nanmean(grid.ambient, axis=1)
    ambient_filled = np.where(np.isfinite(grid.ambient), grid.ambient, ambient[:, None])
    rise = clean[:, TEMP, :] - ambient_filled
    seconds = grid.sample_seconds
    columns = [
        nanmean(clean[:, VIB, :], axis=1),
        _trend(clean[:, VIB, :], seconds)[1],
        nanpercentile(clean[:, VIB, :], 90.0, axis=1),
        nanmean(rise, axis=1),
        _trend(clean[:, TEMP, :], seconds)[0],
        nanmean(current, axis=1),
        _trend(current, seconds)[1],
        nanmean(clean[:, PRESSURE, :], axis=1),
        _trend(clean[:, PRESSURE, :], seconds)[1],
        nanmean(flow, axis=1),
        _trend(flow, seconds)[1],
    ]
    with np.errstate(invalid="ignore"):
        step = (_edge_change(flow) > load_step_flow) | (_edge_change(current) > load_step_current)
    return WindowFeatures(
        features=np.column_stack(columns),
        means=nanmean(clean, axis=2),
        ambient=ambient,
        load=np.column_stack([columns[5], columns[9]]),
        load_step=np.asarray(step, dtype=np.bool_),
    )
