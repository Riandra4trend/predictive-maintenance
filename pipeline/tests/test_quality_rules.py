from __future__ import annotations

import numpy as np
from asset_health.quality.rules import assess, find_spikes
from asset_health.quality.status import FLATLINE, GAP, OK, STUCK
from pipe_helpers import CONFIG, CURRENT, FLOW, SLOTS, TEMP, VIB, grid, profile, running_window, stopped_window

FLOORS = np.array([0.05, 0.15, 0.5, 0.02, 1.0])


def test_an_isolated_spike_is_removed_but_the_ramp_of_a_start_is_not():
    rng = np.random.default_rng(3)
    values = running_window(rng, n=2)
    values[0, TEMP, 12] += 40.0
    values[1, CURRENT, :10] = 0.0
    values[1, CURRENT, 10:13] = [35.0, 70.0, 85.0]
    spikes = find_spikes(values, FLOORS, CONFIG)
    assert np.flatnonzero(spikes[0, TEMP]).tolist() == [12]
    assert not spikes[1, CURRENT].any()
    assert spikes[0].sum() == 1


def test_noise_next_to_a_quiet_stretch_is_not_called_a_spike():
    rng = np.random.default_rng(4)
    values = running_window(rng, n=200)
    spikes = find_spikes(values, FLOORS, CONFIG)
    assert spikes.mean() < 0.0005


def test_one_dead_sensor_cannot_stop_a_running_machine():
    rng = np.random.default_rng(5)
    values = running_window(rng)
    values[0, CURRENT] = 0.0
    quality = assess(grid(values), profile(), CONFIG)
    assert quality.running_fraction[0] == 1.0
    assert quality.status[0, CURRENT] == FLATLINE


def test_a_frozen_reading_is_stuck_only_while_the_process_moves():
    rng = np.random.default_rng(6)
    running, resting = running_window(rng), stopped_window(rng)
    running[0, TEMP] = 61.3
    resting[0, FLOW] = 0.0
    quality = assess(grid(np.concatenate([running, resting])), profile(), CONFIG)
    assert quality.status[0, TEMP] == STUCK
    assert quality.status[1, FLOW] == OK
    assert quality.running_fraction[1] == 0.0


def test_a_rail_reading_is_a_flatline_but_zero_flow_at_rest_is_normal():
    rng = np.random.default_rng(7)
    running, resting = running_window(rng), stopped_window(rng)
    running[0, VIB] = 0.0
    resting[0, VIB] = 0.0
    quality = assess(grid(np.concatenate([running, resting])), profile(), CONFIG)
    assert quality.status[0, VIB] == FLATLINE
    assert quality.status[1, VIB] == FLATLINE
    assert quality.status[1, FLOW] == OK


def test_too_few_samples_is_a_gap():
    rng = np.random.default_rng(8)
    values = running_window(rng)
    values[0, PRESSURE_INDEX, : SLOTS - 10] = np.nan
    quality = assess(grid(values), profile(), CONFIG)
    assert quality.status[0, PRESSURE_INDEX] == GAP
    assert quality.coverage[0, PRESSURE_INDEX] == 10 / SLOTS


PRESSURE_INDEX = 3
