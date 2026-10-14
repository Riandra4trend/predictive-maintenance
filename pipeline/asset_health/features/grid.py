"""Snap samples to the sample grid and lay them out as one row per window.

Timestamps carry a few seconds of source jitter, so each sample is rounded to its nominal slot before it is
placed. Windows are aligned to UTC epoch multiples of the window length, so the batch path and the streaming path
agree on every boundary. When two samples land in one slot (a duplicate delivery), the later one in input order
wins, which makes re-ingesting the same readings idempotent.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np

from ..arrays import BoolArray, FloatArray, Int8Array
from ..config import PipelineConfig
from ..contracts import SIGNALS, Signal


@dataclass(frozen=True)
class SignalSamples:
    ts: FloatArray
    value: FloatArray
    quality: Int8Array

    @classmethod
    def empty(cls) -> SignalSamples:
        return cls(np.empty(0), np.empty(0), np.empty(0, dtype=np.int8))


@dataclass(frozen=True)
class WindowGrid:
    """``values`` and ``quality`` are [windows, signals, slots]; ``ambient`` is [windows, slots]."""

    starts: FloatArray
    values: FloatArray
    quality: Int8Array
    ambient: FloatArray
    sample_seconds: int

    @property
    def n_windows(self) -> int:
        return int(self.starts.shape[0])

    @property
    def slots(self) -> int:
        return int(self.values.shape[2])

    def take(self, selection: slice | BoolArray) -> WindowGrid:
        return WindowGrid(
            starts=self.starts[selection],
            values=self.values[selection],
            quality=self.quality[selection],
            ambient=self.ambient[selection],
            sample_seconds=self.sample_seconds,
        )


def align_down(epoch_seconds: float, window_seconds: int) -> float:
    return float(np.floor(epoch_seconds / window_seconds) * window_seconds)


def _place(samples: SignalSamples, origin: float, n_slots: int, sample_seconds: int) -> tuple[FloatArray, Int8Array]:
    values = np.full(n_slots, np.nan)
    quality = np.zeros(n_slots, dtype=np.int8)
    if samples.ts.size == 0:
        return values, quality
    slot = np.round((samples.ts - origin) / sample_seconds).astype(np.int64)
    inside = np.flatnonzero((slot >= 0) & (slot < n_slots))
    if inside.size == 0:
        return values, quality
    reversed_slots = slot[inside][::-1]
    unique_slots, first_in_reversed = np.unique(reversed_slots, return_index=True)
    last_positions = inside[inside.size - 1 - first_in_reversed]
    values[unique_slots] = samples.value[last_positions]
    quality[unique_slots] = samples.quality[last_positions]
    return values, quality


def build_grid(
    samples: Mapping[Signal, SignalSamples],
    ambient: SignalSamples,
    start: float,
    end: float,
    config: PipelineConfig,
) -> WindowGrid:
    """Windows covering [start, end), both aligned down to window boundaries."""
    origin = align_down(start, config.window_seconds)
    n_windows = max(0, round((align_down(end, config.window_seconds) - origin) / config.window_seconds))
    slots = config.slots
    n_slots = n_windows * slots
    values = np.full((n_windows, len(SIGNALS), slots), np.nan)
    quality = np.zeros((n_windows, len(SIGNALS), slots), dtype=np.int8)
    for index, signal in enumerate(SIGNALS):
        placed, flags = _place(samples.get(signal, SignalSamples.empty()), origin, n_slots, config.sample_seconds)
        values[:, index, :] = placed.reshape(n_windows, slots)
        quality[:, index, :] = flags.reshape(n_windows, slots)
    ambient_values, _ = _place(ambient, origin, n_slots, config.sample_seconds)
    return WindowGrid(
        starts=origin + np.arange(n_windows, dtype=np.float64) * config.window_seconds,
        values=values,
        quality=quality,
        ambient=ambient_values.reshape(n_windows, slots),
        sample_seconds=config.sample_seconds,
    )
