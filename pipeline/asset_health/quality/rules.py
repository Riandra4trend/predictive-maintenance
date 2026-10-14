"""Per-window sensor health rules that need nothing but the window's own samples.

* Bad quality flags and values outside the instrument range are dropped
* Spikes are isolated excursions: far from the median of the surrounding samples (a Hampel filter over seven
  samples inside the window) and a local extremum that jumps away from both neighbours. The scale is the larger
  of the local spread and the window's typical sample-to-sample step, so neither the ramp of a start, nor the noise
  of a running machine next to a stopped stretch, nor a briefly quiet stretch of noise is mistaken for a spike
* The running state is a vote of motor current, flow and vibration, so one dead sensor cannot stop a machine
* Stuck: every valid sample is the same value while the machine runs (a live transmitter always shows noise)
* Flatline: the reading sits on a range rail, which only counts at rest for signals that read zero when stopped
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..arrays import BoolArray, FloatArray, Int8Array, IntArray, nanmax, nanmedian, nanmin
from ..config import PipelineConfig
from ..contracts import SIGNAL_INDEX, SIGNALS, AssetProfile, Signal
from ..features.grid import WindowGrid
from .status import FLATLINE, GAP, OK, STUCK

QUALITY_BAD = 2
CURRENT_RUNNING = 0.10
FLOW_RUNNING = 0.10
VIBRATION_RUNNING_FACTOR = 3.0
VIBRATION_RUNNING_FLOOR = 0.4
SPIKE_NEIGHBOURS = 3


@dataclass(frozen=True)
class WindowQuality:
    clean: FloatArray
    status: Int8Array
    coverage: FloatArray
    spikes: IntArray
    constant_value: FloatArray
    running: BoolArray
    running_fraction: FloatArray


def _column(profile: AssetProfile, field: str) -> FloatArray:
    return np.array([float(getattr(profile.signals[signal], field)) for signal in SIGNALS])


def _drop_invalid(grid: WindowGrid, profile: AssetProfile) -> FloatArray:
    low, high, resolution = (_column(profile, name)[None, :, None] for name in ("low", "high", "resolution"))
    values = grid.values.copy()
    outside = (values < low - resolution / 2) | (values > high + resolution / 2)
    values[(grid.quality >= QUALITY_BAD) | outside] = np.nan
    return values


def _local(values: FloatArray) -> tuple[FloatArray, FloatArray]:
    """Median and MAD over a centred run of samples, never reaching past the window's own edges."""
    half = SPIKE_NEIGHBOURS
    padded = np.pad(values, ((0, 0), (0, 0), (half, half)), constant_values=np.nan)
    runs = np.lib.stride_tricks.sliding_window_view(padded, 2 * half + 1, axis=2)
    median = nanmedian(runs, axis=3)
    mad = nanmedian(np.abs(runs - median[..., None]), axis=3)
    return median, mad


def _difference_scale(values: FloatArray) -> FloatArray:
    """Noise scale from first differences over the window: blind to level shifts, robust to single spikes."""
    steps = np.abs(np.diff(values, axis=2))
    return np.asarray(1.4826 * nanmedian(steps, axis=2, keepdims=True) / np.sqrt(2.0), dtype=np.float64)


def find_spikes(values: FloatArray, noise_floor: FloatArray, config: PipelineConfig) -> BoolArray:
    median, mad = _local(values)
    floor = np.maximum(np.nan_to_num(_difference_scale(values), nan=0.0), noise_floor[None, :, None])
    sigma = np.maximum(1.4826 * mad, floor)
    previous = np.concatenate([np.full((*values.shape[:2], 1), np.nan), values[:, :, :-1]], axis=2)
    following = np.concatenate([values[:, :, 1:], np.full((*values.shape[:2], 1), np.nan)], axis=2)
    to_previous, to_following = values - previous, values - following
    both = np.isfinite(to_previous) & np.isfinite(to_following)
    one_sided = np.where(np.isfinite(to_previous), np.abs(to_previous), np.abs(to_following))
    jump = np.where(both, np.minimum(np.abs(to_previous), np.abs(to_following)), one_sided)
    extremum = np.where(both, to_previous * to_following > 0, True)
    with np.errstate(invalid="ignore"):
        far = np.abs(values - median) > config.spike_sigma * sigma
        steep = jump > config.spike_jump_sigma * sigma
    return np.asarray(np.isfinite(values) & far & steep & extremum, dtype=np.bool_)


def running_vote(clean: FloatArray, profile: AssetProfile) -> tuple[BoolArray, FloatArray]:
    current = clean[:, SIGNAL_INDEX[Signal.MOTOR_CURRENT], :]
    flow = clean[:, SIGNAL_INDEX[Signal.FLOW], :]
    vibration = clean[:, SIGNAL_INDEX[Signal.VIBRATION], :]
    vibration_floor = max(VIBRATION_RUNNING_FACTOR * profile.vib_background, VIBRATION_RUNNING_FLOOR)
    voters = np.stack([current, flow, vibration])
    with np.errstate(invalid="ignore"):
        votes = np.stack(
            [
                current > CURRENT_RUNNING * profile.rated_current,
                flow > FLOW_RUNNING * profile.rated_flow,
                vibration > vibration_floor,
            ]
        )
    available = np.isfinite(voters).sum(axis=0)
    in_favour = (votes & np.isfinite(voters)).sum(axis=0)
    running = (available > 0) & (in_favour >= np.maximum(1, available - 1))
    observed = (available > 0).sum(axis=1)
    fraction = np.where(observed > 0, running.sum(axis=1) / np.maximum(observed, 1), np.nan)
    return np.asarray(running, dtype=np.bool_), np.asarray(fraction, dtype=np.float64)


def assess(grid: WindowGrid, profile: AssetProfile, config: PipelineConfig) -> WindowQuality:
    values = _drop_invalid(grid, profile)
    spikes = find_spikes(values, _column(profile, "noise_floor"), config)
    clean = np.where(spikes, np.nan, values)
    running, running_fraction = running_vote(clean, profile)
    valid = np.isfinite(clean)
    n_valid = valid.sum(axis=2)
    coverage = n_valid / grid.slots
    resolution = _column(profile, "resolution")[None, :]
    lowest, highest = nanmin(clean, axis=2), nanmax(clean, axis=2)
    enough = n_valid >= config.stuck_min_samples
    constant = enough & (highest - lowest < resolution / 2)
    low, high = _column(profile, "low")[None, :, None], _column(profile, "high")[None, :, None]
    half = resolution[:, :, None] / 2
    at_rail = valid & ((np.abs(clean - low) < half) | (np.abs(clean - high) < half))
    rail_share = at_rail.sum(axis=2) / np.maximum(n_valid, 1)
    moving = (np.nan_to_num(running_fraction, nan=0.0) >= 0.5)[:, None]
    rail_ok = np.array([profile.signals[signal].rail_ok_when_stopped for signal in SIGNALS])[None, :]
    flatline = enough & (rail_share >= config.flatline_share) & (moving | ~rail_ok)
    stuck = constant & ~flatline & moving
    status = np.full(n_valid.shape, OK, dtype=np.int8)
    status[stuck] = STUCK
    status[flatline] = FLATLINE
    status[coverage < config.min_coverage] = GAP
    return WindowQuality(
        clean=clean,
        status=status,
        coverage=np.asarray(coverage, dtype=np.float64),
        spikes=np.asarray(spikes.sum(axis=2), dtype=np.int64),
        constant_value=np.where(constant, lowest, np.nan),
        running=running,
        running_fraction=running_fraction,
    )
