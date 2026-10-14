"""Stateful drift detection: one residual moving alone, or a reading at rest that is not where it should be.

While running, a signal is *suspect* when the median of its recent redundancy residuals leaves the normal band,
no other signal's residual has moved over the last day of steady running and its own scatter is unchanged; it is
*drifting* once that lone departure has stayed beyond the drift level for six hours of steady running, which a
real drift easily does and the early hours of a machine fault rarely do. Looking back a full day keeps the slow
thermal recovery after a repair from reading as a temperature sensor drifting on its own, and the scatter check
keeps the first hours of cavitation (head falls and turns noisy before vibration rises) from reading as a pressure
transmitter drifting. Corroboration blocks a verdict before it forms; once confirmed, a drift holds until the
residual returns to normal, as it does after a recalibration.

While stopped and settled, a reading outside its rest tolerance on consecutive windows is an offset. Each source
latches on its own and releases on its own evidence (the running residual back to normal, or the reading back
inside its rest tolerance), and the signal stays masked while either latch holds.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from ..arrays import BoolArray, FloatArray, IntArray
from ..config import PipelineConfig
from ..contracts import SIGNAL_INDEX, Signal
from .redundancy import RedundancyModel
from .rest import RestBaseline

RECENT = 12
WITNESS_MEMORY = 48
RELEASE_SIGMA = 1.5
SUSPECT_SIGMA = 2.0
DRIFTABLE = (SIGNAL_INDEX[Signal.BEARING_TEMP], SIGNAL_INDEX[Signal.DISCHARGE_PRESSURE], SIGNAL_INDEX[Signal.FLOW])
WITNESSES = (SIGNAL_INDEX[Signal.VIBRATION], *DRIFTABLE)


def _flags() -> BoolArray:
    return np.zeros(5, dtype=np.bool_)


@dataclass
class DriftState:
    history: FloatArray = field(default_factory=lambda: np.full((0, 5), np.nan))
    spread_history: FloatArray = field(default_factory=lambda: np.full((0, 5), np.nan))
    witness: FloatArray = field(default_factory=lambda: np.full((0, 5), np.nan))
    running_latch: BoolArray = field(default_factory=_flags)
    rest_latch: BoolArray = field(default_factory=_flags)
    rest_out: IntArray = field(default_factory=lambda: np.zeros(5, dtype=np.int64))
    alone_streak: IntArray = field(default_factory=lambda: np.zeros(5, dtype=np.int64))
    suspect: BoolArray = field(default_factory=_flags)

    @property
    def drifting(self) -> BoolArray:
        return np.asarray(self.running_latch | self.rest_latch, dtype=np.bool_)


class DriftDetector:
    def __init__(self, redundancy: RedundancyModel, rest: RestBaseline, config: PipelineConfig) -> None:
        self.redundancy = redundancy
        self.rest = rest
        self.config = config

    @staticmethod
    def levels(history: FloatArray) -> FloatArray:
        recent = history[-RECENT:]
        out = np.full(recent.shape[1], np.nan)
        for column in range(recent.shape[1]):
            values = recent[:, column][np.isfinite(recent[:, column])]
            if values.size >= RECENT // 2:
                out[column] = float(np.median(values))
        return out

    def running(self, state: DriftState, features: FloatArray, unusable: BoolArray) -> None:
        residual = self.redundancy.residuals(features[None, :])[0]
        spread = self.redundancy.spread_residuals(features[None, :])[0]
        residual[unusable], spread[unusable] = np.nan, np.nan
        state.history = np.vstack([state.history, residual])[-self.config.drift_horizon :]
        state.spread_history = np.vstack([state.spread_history, spread])[-self.config.drift_horizon :]
        levels = self.levels(state.history)
        magnitude = np.abs(np.nan_to_num(levels, nan=0.0))
        noisier = np.abs(np.nan_to_num(self.levels(state.spread_history), nan=0.0))
        state.witness = np.vstack([state.witness, magnitude])[-WITNESS_MEMORY:]
        loudest = state.witness.max(axis=0)
        limit = self.config.drift_corroboration_sigma
        state.suspect = _flags()
        for signal in DRIFTABLE:
            witnesses = [other for other in WITNESSES if other != signal]
            corroborated = noisier[signal] >= limit or any(loudest[other] >= limit for other in witnesses)
            departed = bool(np.isfinite(levels[signal]) and magnitude[signal] >= self.config.drift_level_sigma)
            state.alone_streak[signal] = state.alone_streak[signal] + 1 if departed and not corroborated else 0
            if corroborated or not np.isfinite(levels[signal]):
                continue
            state.suspect[signal] = magnitude[signal] >= SUSPECT_SIGMA
            state.running_latch[signal] |= state.alone_streak[signal] >= self.config.drift_confirm_windows
        state.running_latch &= ~(np.isfinite(levels) & (magnitude < RELEASE_SIGMA))

    def at_rest(self, state: DriftState, readings: FloatArray) -> None:
        if not self.rest.available:
            return
        offsets = self.rest.offsets(readings)
        outside = np.isfinite(offsets) & (offsets > 1.0)
        inside = np.isfinite(offsets) & (offsets <= 1.0)
        state.rest_out = np.where(outside, state.rest_out + 1, np.where(inside, 0, state.rest_out))
        state.rest_latch |= state.rest_out >= self.config.shutdown_confirm_windows
        state.rest_latch &= ~inside
        state.suspect = np.asarray(outside, dtype=np.bool_)
