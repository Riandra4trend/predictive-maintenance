"""Scenarios: which faults hit which assets and when.

The demo scenario is scripted so the dashboard shows each kind of event: faults found and repaired earlier,
faults still developing at the end of the run, and sensor faults of every type. Evaluation scenarios draw faults
at random from a seed, and run-to-failure scenarios degrade one asset until its bearing reaches the limit.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from .catalogue import AssetSpec, AssetType, Duty, Signal, demo_catalogue
from .clock import SimClock, epoch, rng_for
from .machine_faults import MachineFaultSpec
from .sensor_faults import SensorFaultSpec
from .truth import MachineFault, SensorFault

DEMO_SEED = 2026
DEMO_START = epoch(2026, 8, 24, 3)
DEMO_DAYS = 49.0
TRAINING_DAYS = 21.0
SITE_ID = "KRW"
SITE_NAME = "Karawang Demo Plant"


class Scenario(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    seed: int
    start: float
    days: float
    training_days: float
    site_id: str = SITE_ID
    site_name: str = SITE_NAME
    catalogue: list[AssetSpec]
    machine_faults: list[MachineFaultSpec] = []
    sensor_faults: list[SensorFaultSpec] = []
    rotation_phase_days: dict[str, float] = {}

    @property
    def clock(self) -> SimClock:
        return SimClock(start=self.start, days=self.days)


def demo_scenario(days: float = DEMO_DAYS) -> Scenario:
    bearing, cavitation, misalignment = MachineFault.BEARING_WEAR, MachineFault.CAVITATION, MachineFault.MISALIGNMENT
    return Scenario(
        name="demo",
        seed=DEMO_SEED,
        start=DEMO_START,
        days=days,
        training_days=TRAINING_DAYS,
        catalogue=demo_catalogue(),
        rotation_phase_days={"cw": 0.0, "bfw": 8.0, "air": 7.0, "rw": 3.0},
        machine_faults=[
            MachineFaultSpec(
                asset_id="P-201A", fault=bearing, start_day=22.0, repair_day=30.5, life_hours=260.0, curvature=3.2
            ),
            MachineFaultSpec(asset_id="K-301C", fault=misalignment, start_day=23.5, repair_day=28.0, severity=0.6),
            MachineFaultSpec(asset_id="P-601B", fault=cavitation, start_day=25.0, repair_day=29.5, ramp_days=2.0),
            MachineFaultSpec(asset_id="K-301B", fault=misalignment, start_day=33.0, severity=0.55),
            MachineFaultSpec(asset_id="P-101B", fault=bearing, start_day=38.0, life_hours=334.0, curvature=3.0),
            MachineFaultSpec(asset_id="F-401A", fault=bearing, start_day=42.0, life_hours=420.0, curvature=2.6),
            MachineFaultSpec(asset_id="P-501A", fault=cavitation, start_day=45.0, ramp_days=3.0),
        ],
        sensor_faults=[
            SensorFaultSpec(
                asset_id="F-110B", signal=Signal.VIBRATION, fault=SensorFault.FLATLINE, start_day=31.0, end_day=33.5
            ),
            SensorFaultSpec(
                asset_id="P-502A", signal=Signal.FLOW, fault=SensorFault.SPIKES, start_day=36.0, end_day=38.5
            ),
            SensorFaultSpec(
                asset_id="K-301A",
                signal=Signal.DISCHARGE_PRESSURE,
                fault=SensorFault.DRIFT,
                start_day=35.0,
                drift_per_day=0.06,
            ),
            SensorFaultSpec(
                asset_id="F-110C",
                signal=Signal.BEARING_TEMP,
                fault=SensorFault.DRIFT,
                start_day=40.0,
                drift_per_day=1.0,
            ),
            SensorFaultSpec(asset_id="P-101A", signal=Signal.BEARING_TEMP, fault=SensorFault.STUCK, start_day=46.0),
        ],
    )


def _duty_fraction(spec: AssetSpec) -> float:
    if spec.duty is Duty.ROTATION:
        return spec.group_running / spec.group_size
    if spec.duty is Duty.BATCH:
        return 0.55
    return 0.9


def _machine_fault(spec: AssetSpec, seed: int, days: float, training_days: float) -> MachineFaultSpec:
    rng = rng_for(seed, "eval-machine", spec.asset_id)
    choices = (
        list(MachineFault)
        if spec.asset_type is AssetType.PUMP
        else [MachineFault.BEARING_WEAR, MachineFault.MISALIGNMENT]
    )
    fault = MachineFault(str(rng.choice([str(choice) for choice in choices])))
    onset = float(rng.uniform(training_days + 2.0, days - 9.0))
    available_hours = (days - onset) * 24.0 * _duty_fraction(spec)
    return MachineFaultSpec(
        asset_id=spec.asset_id,
        fault=fault,
        start_day=onset,
        life_hours=float(rng.uniform(0.45, 0.85) * available_hours),
        curvature=float(rng.uniform(2.2, 4.0)),
        ramp_days=float(rng.uniform(1.5, 4.0)),
        severity=float(rng.uniform(0.45, 0.8)),
        growth_per_day=float(rng.uniform(0.0, 0.05)),
    )


DRIFT_RATE = {Signal.BEARING_TEMP: (0.6, 1.5), Signal.DISCHARGE_PRESSURE: (0.006, 0.015), Signal.FLOW: (0.01, 0.03)}


def _sensor_fault(spec: AssetSpec, seed: int, days: float, training_days: float) -> SensorFaultSpec:
    rng = rng_for(seed, "eval-sensor", spec.asset_id)
    fault = SensorFault(str(rng.choice([str(choice) for choice in SensorFault])))
    signals = list(DRIFT_RATE) if fault is SensorFault.DRIFT else list(Signal)
    signal = Signal(str(rng.choice([str(choice) for choice in signals])))
    onset = float(rng.uniform(training_days + 1.0, days - 4.0))
    low, high = DRIFT_RATE.get(signal, (0.0, 0.0))
    scale = (
        1.0
        if signal is Signal.BEARING_TEMP
        else (spec.rated_pressure if signal is Signal.DISCHARGE_PRESSURE else spec.rated_flow)
    )
    sign = 1.0 if rng.random() < 0.6 else -1.0
    return SensorFaultSpec(
        asset_id=spec.asset_id,
        signal=signal,
        fault=fault,
        start_day=onset,
        end_day=None if rng.random() < 0.5 else min(days, onset + float(rng.uniform(1.0, 5.0))),
        drift_per_day=sign * float(rng.uniform(low, high)) * scale,
    )


def evaluation_scenario(seed: int, days: float = DEMO_DAYS, training_days: float = TRAINING_DAYS) -> Scenario:
    """A random plant run: about 30 percent of assets get a machine fault and 30 percent a sensor fault."""
    catalogue = demo_catalogue()
    machine: list[MachineFaultSpec] = []
    sensor: list[SensorFaultSpec] = []
    for spec in catalogue:
        draw = rng_for(seed, "eval-assign", spec.asset_id).random()
        if draw < 0.3:
            machine.append(_machine_fault(spec, seed, days, training_days))
        elif draw < 0.6:
            sensor.append(_sensor_fault(spec, seed, days, training_days))
    return Scenario(
        name=f"evaluation-{seed}",
        seed=seed,
        start=DEMO_START,
        days=days,
        training_days=training_days,
        catalogue=catalogue,
        machine_faults=machine,
        sensor_faults=sensor,
    )
