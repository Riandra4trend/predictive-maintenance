"""The whole engine on a small simulated plant: sensor faults go to instrumentation, machine faults to mechanics."""

from __future__ import annotations

import pytest
from asset_health.config import PipelineConfig
from asset_health.demo.plant_adapter import series_samples
from asset_health.evaluation.runner import process_run
from plant_sim.catalogue import Signal
from plant_sim.machine_faults import MachineFaultSpec
from plant_sim.plant import PlantSimulation
from plant_sim.scenario import DEMO_START, Scenario
from plant_sim.sensor_faults import SensorFaultSpec
from plant_sim.truth import MachineFault, SensorFault
from sim_helpers import small_scenario

CONFIG = PipelineConfig()
DAY = 86400.0


@pytest.fixture(scope="module")
def plant() -> tuple[Scenario, dict[str, object]]:
    scenario = small_scenario(
        asset_ids=("F-401A", "F-401B", "K-310"),
        days=16.0,
        machine=[
            MachineFaultSpec(
                asset_id="F-401A", fault=MachineFault.BEARING_WEAR, start_day=10.0, life_hours=150.0, curvature=3.0
            )
        ],
        sensor=[
            SensorFaultSpec(asset_id="F-401B", signal=Signal.BEARING_TEMP, fault=SensorFault.STUCK, start_day=11.0),
            SensorFaultSpec(
                asset_id="K-310",
                signal=Signal.DISCHARGE_PRESSURE,
                fault=SensorFault.DRIFT,
                start_day=10.5,
                drift_per_day=0.08,
            ),
        ],
    )
    scenario = scenario.model_copy(update={"training_days": 8.0})
    simulation = PlantSimulation(scenario)
    ambient = series_samples(simulation.ambient())
    processors = {
        asset_id: process_run(simulation.run_asset(asset_id), ambient, scenario, CONFIG)
        for asset_id in simulation.asset_ids()
    }
    return scenario, processors


def _alerts(processors, asset_id: str, kind: str):
    return [alert for alert in processors[asset_id].alerts if str(alert.kind) == kind]


def test_a_stuck_sensor_raises_an_instrument_advisory_and_never_pages_a_mechanic(plant):
    _, processors = plant
    sensor = _alerts(processors, "F-401B", "sensor")
    assert [(alert.signal, alert.sensor_status) for alert in sensor] == [("bearing_temp", "stuck")]
    assert str(sensor[0].route) == "instrumentation"
    assert _alerts(processors, "F-401B", "machine") == []


def test_a_drifting_transmitter_is_identified_and_kept_away_from_the_machine_channel(plant):
    _, processors = plant
    sensor = _alerts(processors, "K-310", "sensor")
    assert [(alert.signal, alert.sensor_status) for alert in sensor] == [("discharge_pressure", "drift")]
    assert _alerts(processors, "K-310", "machine") == []


def test_a_wearing_bearing_raises_a_machine_alert_led_by_vibration_and_a_remaining_life(plant):
    _, processors = plant
    machine = _alerts(processors, "F-401A", "machine")
    assert len(machine) == 1
    assert machine[0].opened_at > DEMO_START + 10.0 * DAY
    assert "vibration_rms" in machine[0].top_signals(2)
    estimate = processors["F-401A"].rul_estimate
    assert estimate is not None
    assert estimate.onset_at is not None
    assert estimate.onset_at > DEMO_START + 9.5 * DAY
