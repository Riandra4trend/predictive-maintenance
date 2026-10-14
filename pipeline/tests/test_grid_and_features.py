from __future__ import annotations

import numpy as np
import pytest
from asset_health.contracts import Signal
from asset_health.features.extract import FEATURES, extract
from asset_health.features.grid import SignalSamples, align_down, build_grid
from asset_health.quality.rules import assess
from pipe_helpers import CONFIG, CURRENT, FLOW, ORIGIN, SLOTS, TEMP, grid, profile, running_window


def _samples(ts, values):
    return SignalSamples(np.asarray(ts, dtype=float), np.asarray(values, dtype=float), np.zeros(len(ts), np.int8))


def test_samples_snap_to_their_slot_despite_jitter_and_a_duplicate_keeps_the_last_copy():
    minutes = np.arange(60)
    jitter = np.where(minutes % 2 == 0, 3.9, -3.9)
    ts = [*list(ORIGIN + minutes * 60 + jitter), ORIGIN + 5 * 60 + 1.0]
    values = [*list(minutes.astype(float)), 99.0]
    built = build_grid({Signal.FLOW: _samples(ts, values)}, _samples([], []), ORIGIN, ORIGIN + 3600, CONFIG)
    assert built.n_windows == 2
    flow = built.values[:, 4, :].reshape(-1)
    assert flow[5] == 99.0
    np.testing.assert_array_equal(np.delete(flow, 5), np.delete(np.arange(60.0), 5))


def test_windows_align_to_utc_epoch_multiples_and_gaps_stay_missing():
    start = ORIGIN + 17 * 60
    built = build_grid(
        {Signal.FLOW: _samples([ORIGIN + 31 * 60], [1.0])}, _samples([], []), start, start + 3600, CONFIG
    )
    assert built.starts[0] == align_down(start, CONFIG.window_seconds) == ORIGIN
    assert np.isfinite(built.values[:, 4, :]).sum() == 1
    assert np.isnan(built.values[:, 0, :]).all()


def test_features_match_hand_computed_values():
    rng = np.random.default_rng(1)
    values = running_window(rng, load=0.8)
    values[0, TEMP] = 50.0 + np.arange(SLOTS) * 0.1
    window = grid(values, ambient=30.0)
    quality = assess(window, profile(), CONFIG)
    features = extract(quality, window, profile(), CONFIG.load_step_flow, CONFIG.load_step_current)
    row = dict(zip(FEATURES, features.features[0], strict=True))
    assert row["bearing_temp.rise"] == pytest.approx(np.mean(np.round(values[0, TEMP], 2)) - 30.0, abs=1e-9)
    assert row["bearing_temp.slope"] == pytest.approx(6.0, rel=0.01)
    assert row["motor_current.mean"] == pytest.approx(np.mean(np.round(values[0, CURRENT], 2)) / 100.0, abs=1e-9)
    assert row["flow.mean"] == pytest.approx(0.8, abs=0.01)
    assert not features.load_step[0]


def test_a_load_change_inside_a_window_is_flagged():
    rng = np.random.default_rng(2)
    values = running_window(rng, load=0.7)
    values[0, :, 15:] = running_window(rng, load=0.95)[0, :, 15:]
    window = grid(values)
    quality = assess(window, profile(), CONFIG)
    features = extract(quality, window, profile(), CONFIG.load_step_flow, CONFIG.load_step_current)
    assert features.load_step[0]
    assert features.load[0, 1] == pytest.approx(np.mean(values[0, FLOW]) / 100.0, abs=0.01)
