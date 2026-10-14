"""The stateful pass over windows: memory-dependent sensor statuses, operating state and what gets scored.

Window rules alone cannot see a value that stays frozen across a stop, a loose connection that spikes every few
windows, the hours a bearing needs to warm up after a start, or a slow drift. This pass walks the windows in time
order with that memory, so the batch path (all windows at once) and the streaming path (one window at a time)
produce the same result from the same state.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from ..arrays import BoolArray, FloatArray, Int8Array, IntArray
from ..config import PipelineConfig
from ..contracts import SIGNAL_INDEX, SIGNALS, AssetProfile, Signal
from ..detection.regimes import LOW_COVERAGE, SETTLING, STOPPED, TRANSIENT, RegimeModel
from ..features.extract import FEATURES, WindowFeatures
from ..quality.drift import DriftDetector, DriftState
from ..quality.rules import WindowQuality
from ..quality.status import DRIFT, FLATLINE, GAP, MASKING_CODES, OK, SPIKES, STUCK

STEADY = 0
RISE = FEATURES.index("bearing_temp.rise")
TEMP = SIGNAL_INDEX[Signal.BEARING_TEMP]
LOAD_SIGNALS = [SIGNAL_INDEX[Signal.MOTOR_CURRENT], SIGNAL_INDEX[Signal.FLOW]]
MASKING = np.array(sorted(MASKING_CODES), dtype=np.int8)


@dataclass
class SequenceState:
    stuck_value: FloatArray = field(default_factory=lambda: np.full(len(SIGNALS), np.nan))
    spike_history: IntArray = field(default_factory=lambda: np.zeros((0, len(SIGNALS)), dtype=np.int64))
    settle_left: int = 0
    stopped_windows: int = 0
    previous_load: FloatArray = field(default_factory=lambda: np.full(2, np.nan))
    drift: DriftState = field(default_factory=DriftState)


@dataclass(frozen=True)
class SequenceResult:
    status: Int8Array
    masked: BoolArray
    regime: IntArray
    suspect: BoolArray
    settled_rest: BoolArray

    @property
    def scored(self) -> BoolArray:
        return np.asarray(self.regime >= 0, dtype=np.bool_)


class Sequencer:
    def __init__(
        self,
        profile: AssetProfile,
        config: PipelineConfig,
        regimes: RegimeModel | None = None,
        drift: DriftDetector | None = None,
    ) -> None:
        self.config = config
        self.regimes = regimes
        self.drift = drift
        self.resolution = np.array([profile.signals[signal].resolution for signal in SIGNALS])

    def _stuck(self, state: SequenceState, value: FloatArray, status: Int8Array) -> None:
        remembered = state.stuck_value
        same = np.isfinite(remembered) & np.isfinite(value) & (np.abs(value - remembered) < self.resolution / 2)
        status[same & (status == OK)] = STUCK
        keep = status == GAP
        state.stuck_value = np.where(keep, remembered, np.where(status == STUCK, value, np.nan))

    def _spikes(self, state: SequenceState, spikes: IntArray, status: Int8Array) -> None:
        memory = self.config.spike_memory_windows
        state.spike_history = np.vstack([state.spike_history, spikes])[-memory:]
        recent = state.spike_history.sum(axis=0)
        status[(recent >= self.config.spike_status_count) & (status == OK)] = SPIKES

    def _stepped(self, state: SequenceState, load: FloatArray) -> bool:
        """A load change since the previous running window, judged on the load signals that can be trusted."""
        change = np.abs(load - state.previous_load)
        limits = np.array([self.config.load_step_current, self.config.load_step_flow])
        state.previous_load = np.where(np.isfinite(load), load, state.previous_load)
        return bool(np.any(np.isfinite(change) & (change > limits)))

    def _operating(self, state: SequenceState, running_fraction: float, load_step: bool, load: FloatArray) -> int:
        config = self.config
        if not np.isfinite(running_fraction):
            return LOW_COVERAGE
        if running_fraction < config.stopped_running_fraction:
            state.stopped_windows += 1
            state.settle_left = config.settle_after_start
            state.previous_load = np.full(2, np.nan)
            return STOPPED
        state.stopped_windows = 0
        stepped = self._stepped(state, load)
        if running_fraction < config.steady_running_fraction:
            state.settle_left = max(state.settle_left, config.settle_after_start)
            return TRANSIENT
        if load_step or stepped:
            state.settle_left = max(state.settle_left, config.settle_after_step)
            return TRANSIENT
        if state.settle_left > 0:
            state.settle_left -= 1
            return SETTLING
        return STEADY

    def _check_drift(
        self, state: SequenceState, features: WindowFeatures, w: int, regime: int, status: Int8Array
    ) -> BoolArray:
        if self.drift is None:
            return np.zeros(len(SIGNALS), dtype=np.bool_)
        unusable = np.isin(status, [GAP, STUCK, FLATLINE])
        if regime == STEADY:
            self.drift.running(state.drift, features.features[w], unusable)
        elif regime == STOPPED and state.stopped_windows >= self.config.shutdown_settled_windows:
            readings = features.means[w].copy()
            readings[TEMP] = features.features[w, RISE]
            readings[unusable] = np.nan
            self.drift.at_rest(state.drift, readings)
        status[state.drift.drifting & np.isin(status, [OK, SPIKES])] = DRIFT
        return np.asarray(state.drift.suspect.copy(), dtype=np.bool_)

    def run(self, quality: WindowQuality, features: WindowFeatures, state: SequenceState) -> SequenceResult:
        n = quality.status.shape[0]
        status = quality.status.copy()
        regime = np.zeros(n, dtype=np.int64)
        suspect = np.zeros((n, len(SIGNALS)), dtype=np.bool_)
        settled_rest = np.zeros(n, dtype=np.bool_)
        for w in range(n):
            self._stuck(state, quality.constant_value[w], status[w])
            self._spikes(state, quality.spikes[w], status[w])
            load = np.where(np.isin(status[w, LOAD_SIGNALS], MASKING), np.nan, features.load[w])
            regime[w] = self._operating(state, float(quality.running_fraction[w]), bool(features.load_step[w]), load)
            settled_rest[w] = regime[w] == STOPPED and state.stopped_windows >= self.config.shutdown_settled_windows
            suspect[w] = self._check_drift(state, features, w, int(regime[w]), status[w])
            usable = int((~np.isin(status[w], MASKING)).sum())
            if regime[w] == STEADY and usable < self.config.min_signals_scored:
                regime[w] = LOW_COVERAGE
        masked = np.isin(status, MASKING)
        steady = np.flatnonzero(regime == STEADY)
        if self.regimes is not None and steady.size:
            load = features.load[steady].copy()
            load[masked[steady][:, LOAD_SIGNALS]] = np.nan
            regime[steady] = self.regimes.assign(load)
        return SequenceResult(status, masked, regime, suspect, settled_rest)
