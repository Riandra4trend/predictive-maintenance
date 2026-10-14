from __future__ import annotations

import json

import numpy as np
from plant_sim.artefacts import JITTER_SECONDS
from plant_sim.catalogue import SIGNALS, Signal
from plant_sim.plant import PlantSimulation
from plant_sim.run_to_failure import run_to_failure_scenarios
from plant_sim.scenario import DEMO_START, demo_scenario, evaluation_scenario
from plant_sim.telemetry import ambient_telemetry, asset_telemetry, merge_arrivals
from plant_sim.truth import FaultCategory, SensorFault
from sim_helpers import small_scenario


def test_samples_carry_jitter_gaps_and_quality_flags_near_gaps():
    run = PlantSimulation(small_scenario(days=8.0)).run_asset("P-101A")
    series = run.signals[Signal.FLOW]
    offsets = (series.ts - DEMO_START) - np.round((series.ts - DEMO_START) / 60.0) * 60.0
    assert np.abs(offsets).max() <= JITTER_SECONDS
    assert np.abs(offsets).mean() > 0.5
    assert series.ts.size < run.running.size
    assert 0 < np.count_nonzero(series.quality) < 0.02 * series.ts.size


def test_demo_scenario_covers_every_fault_type_and_keeps_training_clean():
    scenario = demo_scenario()
    machine_faults = {fault.fault for fault in scenario.machine_faults}
    sensor_faults = {fault.fault for fault in scenario.sensor_faults}
    assert len(machine_faults) == 3
    assert sensor_faults == set(SensorFault)
    starts = [f.start_day for f in scenario.machine_faults] + [f.start_day for f in scenario.sensor_faults]
    assert min(starts) > scenario.training_days


def test_evaluation_scenarios_are_seeded_and_only_drift_supported_signals():
    first, again, other = evaluation_scenario(1), evaluation_scenario(1), evaluation_scenario(2)
    assert first == again
    assert first != other
    for scenario in (first, other):
        for fault in scenario.sensor_faults:
            if fault.fault is SensorFault.DRIFT:
                assert fault.signal in (Signal.BEARING_TEMP, Signal.DISCHARGE_PRESSURE, Signal.FLOW)
        faulty = len(scenario.machine_faults) + len(scenario.sensor_faults)
        assert 4 <= faulty <= 20


def test_run_to_failure_trajectories_fail_inside_the_run():
    scenarios = run_to_failure_scenarios(3, seed=5)
    for scenario in scenarios:
        run = PlantSimulation(scenario).run_asset(scenario.catalogue[0].asset_id)
        episode = run.episodes[0]
        assert episode.category is FaultCategory.MACHINE
        assert episode.failure_at is not None
        assert episode.failure_at < scenario.clock.end


def test_telemetry_arrives_out_of_order_with_duplicates_and_parses():
    simulation = PlantSimulation(small_scenario(days=3.0))
    run = simulation.run_asset("P-101A")
    window = (DEMO_START + 86400.0, DEMO_START + 2 * 86400.0)
    messages = list(
        merge_arrivals(
            [
                asset_telemetry("KRW", run, window, seed=1),
                ambient_telemetry("KRW", simulation.ambient(), window, seed=1),
            ]
        )
    )
    arrivals = [message.arrival for message in messages]
    assert arrivals == sorted(arrivals)
    bodies = [json.loads(message.payload) for message in messages]
    event_times = [body["ts"] for body in bodies]
    assert event_times != sorted(event_times)
    keys = [(body["asset_id"], body["signal"], body["ts"]) for body in bodies]
    assert len(set(keys)) < len(keys)
    assert {body["signal"] for body in bodies} == {str(signal) for signal in SIGNALS} | {"ambient_temp"}
    assert messages[0].topic.startswith("plant/KRW/")
