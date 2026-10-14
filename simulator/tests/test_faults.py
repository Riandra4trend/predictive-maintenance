from __future__ import annotations

import numpy as np
import pytest
from plant_sim.catalogue import Signal, demo_catalogue
from plant_sim.machine_faults import MachineFaultSpec, bearing_damage, healthy_vibration_at
from plant_sim.plant import PlantSimulation, running_hours
from plant_sim.scenario import DEMO_START
from plant_sim.sensor_faults import SensorFaultSpec
from plant_sim.truth import FaultCategory, MachineFault, SensorFault
from sim_helpers import small_scenario

DAY = 86400.0


def _between(series, start_day, end_day):
    keep = (series.ts >= DEMO_START + start_day * DAY) & (series.ts < DEMO_START + end_day * DAY)
    return series.value[keep]


def test_bearing_damage_is_zero_at_onset_one_at_the_limit_and_convex():
    hours = np.array([0.0, 50.0, 100.0, 150.0, 200.0])
    damage = bearing_damage(hours, life_hours=200.0, curvature=3.0)
    assert damage[0] == 0.0
    assert damage[-1] == pytest.approx(1.0)
    assert np.all(np.diff(damage, 2) > 0)


def test_bearing_wear_raises_vibration_and_records_the_remaining_life():
    fault = MachineFaultSpec(asset_id="F-401A", fault=MachineFault.BEARING_WEAR, start_day=3.0, life_hours=300.0)
    run = PlantSimulation(small_scenario(asset_ids=("F-401A",), days=12.0, machine=[fault])).run_asset("F-401A")
    vibration = run.signals[Signal.VIBRATION]
    assert np.median(_between(vibration, 11.0, 12.0)) > 1.25 * np.median(_between(vibration, 1.0, 3.0))
    episode = run.episodes[0]
    hours = running_hours(run, 60)
    onset_index = round((episode.start - DEMO_START) / 60.0)
    expected = 300.0 - (hours[-1] - hours[onset_index])
    assert episode.rul_hours_at_end == pytest.approx(expected, abs=0.1)
    assert episode.failure_at is None


def test_a_failed_bearing_trips_the_machine_and_ends_the_episode():
    fault = MachineFaultSpec(asset_id="F-401A", fault=MachineFault.BEARING_WEAR, start_day=2.0, life_hours=60.0)
    run = PlantSimulation(small_scenario(asset_ids=("F-401A",), days=8.0, machine=[fault])).run_asset("F-401A")
    episode = run.episodes[0]
    assert episode.failure_at is not None
    assert episode.end == episode.failure_at
    after = round((episode.failure_at - DEMO_START) / 60.0) + 1
    assert not run.running[after:].any()
    spec = next(spec for spec in demo_catalogue() if spec.asset_id == "F-401A")
    assert spec.vib_limit > healthy_vibration_at(spec, 0.9)


def test_cavitation_lowers_head_and_raises_vibration_at_high_flow():
    fault = MachineFaultSpec(asset_id="P-101A", fault=MachineFault.CAVITATION, start_day=4.0, ramp_days=1.0)
    healthy = PlantSimulation(small_scenario(days=9.0)).run_asset("P-101A")
    sick = PlantSimulation(small_scenario(days=9.0, machine=[fault])).run_asset("P-101A")
    pressure_drop = np.median(_between(healthy.signals[Signal.DISCHARGE_PRESSURE], 6, 9)) - np.median(
        _between(sick.signals[Signal.DISCHARGE_PRESSURE], 6, 9)
    )
    assert pressure_drop > 0.1
    assert np.std(_between(sick.signals[Signal.VIBRATION], 6, 9)) > np.std(
        _between(healthy.signals[Signal.VIBRATION], 6, 9)
    )


def test_misalignment_raises_current_and_bearing_temperature():
    fault = MachineFaultSpec(asset_id="F-401A", fault=MachineFault.MISALIGNMENT, start_day=3.0, severity=0.7)
    scenario = small_scenario(asset_ids=("F-401A",), days=6.0)
    healthy = PlantSimulation(scenario).run_asset("F-401A")
    sick = PlantSimulation(small_scenario(asset_ids=("F-401A",), days=6.0, machine=[fault])).run_asset("F-401A")
    for signal, margin in ((Signal.BEARING_TEMP, 3.0), (Signal.VIBRATION, 0.5)):
        gain = np.median(_between(sick.signals[signal], 4, 6)) - np.median(_between(healthy.signals[signal], 4, 6))
        assert gain > margin
    assert sick.episodes[0].category is FaultCategory.MACHINE


def _sensor_run(fault: SensorFault, signal: Signal, drift: float = 0.0):
    spec = SensorFaultSpec(
        asset_id="F-401A", signal=signal, fault=fault, start_day=3.0, drift_per_day=drift, spike_rate=0.05
    )
    return PlantSimulation(small_scenario(asset_ids=("F-401A",), days=6.0, sensor=[spec])).run_asset("F-401A")


def test_stuck_sensor_repeats_one_exact_value():
    values = _between(_sensor_run(SensorFault.STUCK, Signal.BEARING_TEMP).signals[Signal.BEARING_TEMP], 3.01, 6)
    assert np.unique(values).size == 1


def test_flatline_pins_the_reading_to_a_range_rail():
    temperature = _sensor_run(SensorFault.FLATLINE, Signal.BEARING_TEMP).signals[Signal.BEARING_TEMP]
    assert np.all(_between(temperature, 3.01, 6) == 150.0)
    vibration = _sensor_run(SensorFault.FLATLINE, Signal.VIBRATION).signals[Signal.VIBRATION]
    assert np.all(_between(vibration, 3.01, 6) == 0.0)


def test_drift_adds_a_bias_that_grows_with_time():
    healthy = PlantSimulation(small_scenario(asset_ids=("F-401A",), days=6.0)).run_asset("F-401A")
    drifted = _sensor_run(SensorFault.DRIFT, Signal.BEARING_TEMP, drift=2.0)
    bias = _between(drifted.signals[Signal.BEARING_TEMP], 5, 6) - _between(healthy.signals[Signal.BEARING_TEMP], 5, 6)
    assert np.median(bias) == pytest.approx(2.0 * 2.5, abs=0.4)


def test_spikes_are_isolated_outliers():
    healthy = PlantSimulation(small_scenario(asset_ids=("F-401A",), days=6.0)).run_asset("F-401A")
    spiky = _sensor_run(SensorFault.SPIKES, Signal.MOTOR_CURRENT)
    difference = _between(spiky.signals[Signal.MOTOR_CURRENT], 3.01, 6) - _between(
        healthy.signals[Signal.MOTOR_CURRENT], 3.01, 6
    )
    share = np.mean(np.abs(difference) > 20.0)
    assert 0.02 < share < 0.08
    assert np.all(
        np.abs(
            _between(spiky.signals[Signal.MOTOR_CURRENT], 0, 2.99)
            - _between(healthy.signals[Signal.MOTOR_CURRENT], 0, 2.99)
        )
        < 1e-9
    )
