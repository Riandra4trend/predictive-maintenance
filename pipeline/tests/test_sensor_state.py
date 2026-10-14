from __future__ import annotations

import numpy as np
from asset_health.contracts import SIGNAL_INDEX, Signal
from asset_health.features.extract import FEATURES, extract
from asset_health.processing.sequence import Sequencer, SequenceState
from asset_health.quality.drift import DriftDetector, DriftState
from asset_health.quality.redundancy import fit_redundancy
from asset_health.quality.rest import fit_rest
from asset_health.quality.rules import assess
from asset_health.quality.status import DRIFT, SPIKES, STUCK
from pipe_helpers import CONFIG, TEMP, grid, profile, running_window, stopped_window

RISE = FEATURES.index("bearing_temp.rise")
PRESSURE = SIGNAL_INDEX[Signal.DISCHARGE_PRESSURE]


def _run(values: np.ndarray, sequencer: Sequencer | None = None, state: SequenceState | None = None):
    window = grid(values)
    quality = assess(window, profile(), CONFIG)
    features = extract(quality, window, profile(), CONFIG.load_step_flow, CONFIG.load_step_current)
    return (sequencer or Sequencer(profile(), CONFIG)).run(quality, features, state or SequenceState()), features


def test_a_value_frozen_across_a_stop_stays_stuck():
    rng = np.random.default_rng(10)
    values = np.concatenate([running_window(rng, n=2), stopped_window(rng, n=2)])
    values[:, TEMP] = 61.3
    result, _ = _run(values)
    assert (result.status[:, TEMP] == STUCK).all()
    assert result.masked[:, TEMP].all()


def test_spikes_spread_over_several_windows_raise_a_spikes_status():
    rng = np.random.default_rng(11)
    values = running_window(rng, n=6)
    for w in range(6):
        values[w, PRESSURE, 10] += 2.0
    result, _ = _run(values)
    assert result.status[3, PRESSURE] == SPIKES
    assert not result.masked[3, PRESSURE]


def _training(rng: np.random.Generator, n: int = 240) -> tuple[np.ndarray, np.ndarray]:
    loads = rng.choice([0.7, 0.8, 0.9, 1.0], n)
    values = np.concatenate([running_window(rng, load=float(load)) for load in loads])
    _, features = _run(values)
    return features.features, values


def _detector(rng: np.random.Generator) -> DriftDetector:
    features, _ = _training(rng)
    resting = stopped_window(rng, n=12)
    rest = resting.mean(axis=2)
    rest[:, TEMP] = rest[:, TEMP] - 28.0
    return DriftDetector(fit_redundancy(features), fit_rest(rest, np.array([0.05, 0.15, 0.5, 0.02, 1.0])), CONFIG)


def test_a_temperature_drift_alone_is_confirmed_after_it_persists():
    rng = np.random.default_rng(12)
    detector, state = _detector(rng), DriftState()
    for step in range(60):
        values = running_window(rng, load=float(rng.choice([0.7, 0.8, 0.9])))
        values[0, TEMP] += 0.25 * step
        _, features = _run(values)
        detector.running(state, features.features[0], np.zeros(5, dtype=bool))
    assert state.drifting[TEMP]
    assert not state.drifting[PRESSURE]


def test_a_temperature_rise_with_rising_vibration_is_a_machine_matter():
    rng = np.random.default_rng(13)
    detector, state = _detector(rng), DriftState()
    for step in range(60):
        values = running_window(rng, load=0.8)
        values[0, TEMP] += 0.25 * step
        values[0, 0] += 0.03 * step
        _, features = _run(values)
        detector.running(state, features.features[0], np.zeros(5, dtype=bool))
    assert not state.drifting.any()


def test_a_settled_shutdown_reveals_a_temperature_offset():
    rng = np.random.default_rng(14)
    detector, state = _detector(rng), DriftState()
    for _ in range(3):
        readings = stopped_window(rng).mean(axis=2)[0]
        readings[TEMP] = readings[TEMP] - 28.0 + 9.0
        detector.at_rest(state, readings)
    assert state.drifting[TEMP]
    healthy = stopped_window(rng).mean(axis=2)[0]
    healthy[TEMP] -= 28.0
    detector.at_rest(state, healthy)
    assert not state.drifting[TEMP]


def test_a_confirmed_drift_marks_the_signal_drifting_in_the_sequence():
    rng = np.random.default_rng(15)
    detector = _detector(rng)
    sequencer = Sequencer(profile(), CONFIG, None, detector)
    state = SequenceState()
    statuses = []
    for step in range(70):
        values = running_window(rng, load=0.8)
        values[0, TEMP] += 0.25 * step
        result, _ = _run(values, sequencer, state)
        statuses.append(int(result.status[0, TEMP]))
    assert statuses[-1] == DRIFT
    assert DRIFT not in statuses[:10]
