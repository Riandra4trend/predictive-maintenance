from __future__ import annotations

import numpy as np
from plant_sim.ambient import ambient_temperature
from plant_sim.catalogue import Signal
from plant_sim.clock import SimClock, local_hour
from plant_sim.physics import start_indices
from plant_sim.plant import PlantSimulation
from plant_sim.scenario import DEMO_START
from sim_helpers import small_scenario


def _on_grid(run, signal):
    series = run.signals[signal]
    index = np.round((series.ts - DEMO_START) / 60.0).astype(int)
    grid = np.full(run.running.shape[0], np.nan)
    grid[index] = series.value
    return grid


def test_same_seed_gives_identical_series_and_another_seed_does_not():
    first = PlantSimulation(small_scenario(seed=11)).run_asset("P-101A")
    again = PlantSimulation(small_scenario(seed=11)).run_asset("P-101A")
    other = PlantSimulation(small_scenario(seed=12)).run_asset("P-101A")
    np.testing.assert_array_equal(first.signals[Signal.FLOW].value, again.signals[Signal.FLOW].value)
    assert not np.array_equal(first.signals[Signal.FLOW].value[:500], other.signals[Signal.FLOW].value[:500])


def test_ambient_is_hotter_in_the_afternoon_than_before_dawn():
    clock = SimClock(start=DEMO_START, days=20.0)
    ambient = ambient_temperature(clock, seed=3)
    hours = local_hour(clock.times())
    afternoon = ambient[(hours >= 13.5) & (hours < 14.5)].mean()
    dawn = ambient[(hours >= 4.5) & (hours < 5.5)].mean()
    assert afternoon - dawn > 4.0
    assert ambient.min() > 20.0
    assert ambient.max() < 38.0


def test_pump_follows_its_head_curve_and_reads_zero_when_stopped():
    run = PlantSimulation(small_scenario(days=10.0, phases={"cw": 12.0})).run_asset("P-101A")
    flow, pressure = _on_grid(run, Signal.FLOW), _on_grid(run, Signal.DISCHARGE_PRESSURE)
    current = _on_grid(run, Signal.MOTOR_CURRENT)
    settled = np.convolve(run.running.astype(float), np.ones(10), mode="full")[: run.running.size] == 10
    steady = settled & np.isfinite(flow) & np.isfinite(pressure) & np.isfinite(current)
    assert np.corrcoef(flow[steady], pressure[steady])[0, 1] < -0.8
    assert np.corrcoef(flow[steady], current[steady])[0, 1] > 0.8
    stopped = ~run.running & np.isfinite(flow) & np.isfinite(current)
    assert stopped.sum() > 100
    assert np.all(flow[stopped] == 0.0)
    assert np.all(current[stopped] < 1.5)
    vibration = _on_grid(run, Signal.VIBRATION)
    assert np.nanmedian(vibration[~run.running]) < 0.3 < np.nanmedian(vibration[run.running])


def test_bearing_temperature_lags_a_start():
    run = PlantSimulation(small_scenario(asset_ids=("P-501A",), days=6.0)).run_asset("P-501A")
    temperature = _on_grid(run, Signal.BEARING_TEMP)
    starts = [s for s in start_indices(run.running) if s > 200 and run.running[s : s + 180].all()]
    assert starts
    start = starts[0]
    early = np.nanmean(temperature[start + 2 : start + 6])
    settled = np.nanmean(temperature[start + 150 : start + 170])
    assert settled - early > 8.0


def test_rotation_stops_one_pump_of_three_at_a_time():
    simulation = PlantSimulation(small_scenario(asset_ids=("P-101A", "P-101B", "P-101C"), days=21.0))
    running = np.vstack([simulation.run_asset(asset_id).running for asset_id in simulation.asset_ids()])
    planned = running.sum(axis=0)
    assert np.mean(planned == 2) > 0.9
    assert all(0.55 < row.mean() < 0.72 for row in running)
