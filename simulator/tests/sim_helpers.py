"""Small scenarios for fast simulator tests."""

from __future__ import annotations

from plant_sim.catalogue import demo_catalogue
from plant_sim.machine_faults import MachineFaultSpec
from plant_sim.scenario import DEMO_START, Scenario
from plant_sim.sensor_faults import SensorFaultSpec


def small_scenario(
    asset_ids: tuple[str, ...] = ("P-101A",),
    days: float = 6.0,
    machine: list[MachineFaultSpec] | None = None,
    sensor: list[SensorFaultSpec] | None = None,
    seed: int = 7,
    phases: dict[str, float] | None = None,
) -> Scenario:
    catalogue = [spec for spec in demo_catalogue() if spec.asset_id in asset_ids]
    return Scenario(
        name="test",
        seed=seed,
        start=DEMO_START,
        days=days,
        training_days=days / 2,
        catalogue=catalogue,
        machine_faults=machine or [],
        sensor_faults=sensor or [],
        rotation_phase_days=phases if phases is not None else {"cw": 0.0},
    )
