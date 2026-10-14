"""Vocabulary and asset register of the synthetic plant: signals, instruments, asset types and duty patterns.

Every asset carries the same five signals; the units and instrument ranges depend on the asset type. The site
also has one ambient temperature tag shared by all assets.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class Signal(StrEnum):
    VIBRATION = "vibration_rms"
    BEARING_TEMP = "bearing_temp"
    MOTOR_CURRENT = "motor_current"
    DISCHARGE_PRESSURE = "discharge_pressure"
    FLOW = "flow"


SIGNALS: tuple[Signal, ...] = tuple(Signal)
AMBIENT_SIGNAL = "ambient_temp"
SITE_ASSET_ID = "SITE"


class AssetType(StrEnum):
    PUMP = "pump"
    COMPRESSOR = "compressor"
    FAN = "fan"


class Duty(StrEnum):
    CONTINUOUS = "continuous"
    ROTATION = "rotation"
    BATCH = "batch"
    VFD_AMBIENT = "vfd_ambient"
    VFD_LOAD = "vfd_load"


class Instrument(BaseModel):
    """A field instrument: engineering range, display resolution and measurement noise."""

    model_config = ConfigDict(frozen=True)

    unit: str
    low: float
    high: float
    resolution: float
    noise_abs: float
    noise_rel: float = 0.0


class AssetSpec(BaseModel):
    """One rotating asset with its nameplate values, duty pattern and instruments."""

    model_config = ConfigDict(frozen=True)

    asset_id: str
    name: str
    area: str
    asset_type: AssetType
    duty: Duty
    group: str
    group_index: int
    group_size: int
    group_running: int
    rated_flow: float
    rated_current: float
    rated_pressure: float
    static_pressure: float
    vib_base: float
    vib_background: float
    vib_limit: float
    temp_rise: float
    staged: bool
    instruments: dict[Signal, Instrument]


def _instruments(asset_type: AssetType, flow: float, current: float, pressure_high: float) -> dict[Signal, Instrument]:
    flow_unit = "Nm3/h" if asset_type is AssetType.COMPRESSOR else "m3/h"
    pressure_unit = "Pa" if asset_type is AssetType.FAN else "bar"
    flow_resolution = 10.0 if flow > 20000 else 1.0 if flow > 500 else 0.1
    pressure_resolution = 0.01 if pressure_high <= 20 else 0.1 if pressure_high <= 200 else 1.0
    return {
        Signal.VIBRATION: Instrument(unit="mm/s", low=0.0, high=25.0, resolution=0.01, noise_abs=0.02, noise_rel=0.04),
        Signal.BEARING_TEMP: Instrument(unit="degC", low=0.0, high=150.0, resolution=0.1, noise_abs=0.15),
        Signal.MOTOR_CURRENT: Instrument(
            unit="A", low=0.0, high=round(current * 1.5), resolution=0.1, noise_abs=0.3, noise_rel=0.006
        ),
        Signal.DISCHARGE_PRESSURE: Instrument(
            unit=pressure_unit,
            low=0.0,
            high=pressure_high,
            resolution=pressure_resolution,
            noise_abs=max(pressure_resolution, pressure_high * 0.0015),
        ),
        Signal.FLOW: Instrument(
            unit=flow_unit, low=0.0, high=round(flow * 1.5), resolution=flow_resolution, noise_abs=0.0, noise_rel=0.01
        ),
    }


def _asset(
    asset_id: str,
    name: str,
    area: str,
    asset_type: AssetType,
    duty: Duty,
    group: tuple[str, int, int, int],
    nameplate: tuple[float, float, float, float, float],
    vib: tuple[float, float, float],
    temp_rise: float,
    staged: bool = False,
) -> AssetSpec:
    group_name, group_index, group_size, group_running = group
    flow, current, pressure, static_pressure, pressure_high = nameplate
    vib_base, vib_background, vib_limit = vib
    return AssetSpec(
        asset_id=asset_id,
        name=name,
        area=area,
        asset_type=asset_type,
        duty=duty,
        group=group_name,
        group_index=group_index,
        group_size=group_size,
        group_running=group_running,
        rated_flow=flow,
        rated_current=current,
        rated_pressure=pressure,
        static_pressure=static_pressure,
        vib_base=vib_base,
        vib_background=vib_background,
        vib_limit=vib_limit,
        temp_rise=temp_rise,
        staged=staged,
        instruments=_instruments(asset_type, flow, current, pressure_high),
    )


PUMP, COMPRESSOR, FAN = AssetType.PUMP, AssetType.COMPRESSOR, AssetType.FAN
CW, BFW, AIR, FLUE, TRANSFER, WATER = (
    "Cooling water",
    "Boiler feed water",
    "Process air",
    "Flue gas",
    "Product transfer",
    "Raw water and utilities",
)


def demo_catalogue() -> list[AssetSpec]:
    """The 24 assets of the synthetic Karawang demo plant, grouped by plant area."""
    cw_pump = ((1800.0, 410.0, 4.2, 1.3, 10.0), (1.9, 0.16, 7.1), 31.0)
    cw_fan = ((1_050_000.0, 165.0, 240.0, 0.0, 600.0), (2.3, 0.18, 7.1), 24.0)
    bfw = ((120.0, 265.0, 92.0, 6.0, 160.0), (2.4, 0.15, 7.1), 34.0)
    air = ((2400.0, 330.0, 7.0, 0.3, 16.0), (2.8, 0.2, 7.1), 38.0)
    flue = ((240_000.0, 290.0, 3100.0, 0.0, 6000.0), (2.6, 0.2, 7.1), 27.0)
    transfer = ((220.0, 96.0, 5.6, 0.8, 10.0), (1.6, 0.12, 7.1), 28.0)
    raw = ((640.0, 150.0, 3.4, 0.6, 10.0), (1.7, 0.14, 7.1), 29.0)
    return [
        _asset("P-101A", "Cooling water pump A", CW, PUMP, Duty.ROTATION, ("cw", 0, 3, 2), *cw_pump),
        _asset("P-101B", "Cooling water pump B", CW, PUMP, Duty.ROTATION, ("cw", 1, 3, 2), *cw_pump),
        _asset("P-101C", "Cooling water pump C", CW, PUMP, Duty.ROTATION, ("cw", 2, 3, 2), *cw_pump),
        _asset("F-110A", "Cooling tower fan A", CW, FAN, Duty.VFD_AMBIENT, ("ct", 0, 3, 2), *cw_fan),
        _asset("F-110B", "Cooling tower fan B", CW, FAN, Duty.VFD_AMBIENT, ("ct", 1, 3, 2), *cw_fan),
        _asset("F-110C", "Cooling tower fan C", CW, FAN, Duty.VFD_AMBIENT, ("ct", 2, 3, 2), *cw_fan, staged=True),
        _asset("P-201A", "Boiler feed pump A", BFW, PUMP, Duty.ROTATION, ("bfw", 0, 3, 2), *bfw),
        _asset("P-201B", "Boiler feed pump B", BFW, PUMP, Duty.ROTATION, ("bfw", 1, 3, 2), *bfw),
        _asset("P-201C", "Boiler feed pump C", BFW, PUMP, Duty.ROTATION, ("bfw", 2, 3, 2), *bfw),
        _asset("K-301A", "Process air compressor A", AIR, COMPRESSOR, Duty.ROTATION, ("air", 0, 3, 2), *air),
        _asset("K-301B", "Process air compressor B", AIR, COMPRESSOR, Duty.ROTATION, ("air", 1, 3, 2), *air),
        _asset("K-301C", "Process air compressor C", AIR, COMPRESSOR, Duty.ROTATION, ("air", 2, 3, 2), *air),
        _asset("F-401A", "Induced draft fan A", FLUE, FAN, Duty.VFD_LOAD, ("id", 0, 2, 2), *flue),
        _asset("F-401B", "Induced draft fan B", FLUE, FAN, Duty.VFD_LOAD, ("id", 1, 2, 2), *flue),
        _asset("F-402", "Forced draft fan", FLUE, FAN, Duty.VFD_LOAD, ("fd", 0, 1, 1), *flue),
        _asset("P-501A", "Product transfer pump A", TRANSFER, PUMP, Duty.BATCH, ("pt1", 0, 2, 1), *transfer),
        _asset("P-501B", "Product transfer pump B", TRANSFER, PUMP, Duty.BATCH, ("pt1", 1, 2, 1), *transfer),
        _asset("P-502A", "Loading pump A", TRANSFER, PUMP, Duty.BATCH, ("pt2", 0, 2, 1), *transfer),
        _asset("P-502B", "Loading pump B", TRANSFER, PUMP, Duty.BATCH, ("pt2", 1, 2, 1), *transfer),
        _asset("P-601A", "Raw water intake pump A", WATER, PUMP, Duty.ROTATION, ("rw", 0, 2, 1), *raw),
        _asset("P-601B", "Raw water intake pump B", WATER, PUMP, Duty.ROTATION, ("rw", 1, 2, 1), *raw),
        _asset("P-602", "Effluent pump", WATER, PUMP, Duty.BATCH, ("ef", 0, 1, 1), *raw),
        _asset("K-310", "Instrument air compressor", WATER, COMPRESSOR, Duty.CONTINUOUS, ("ia", 0, 1, 1), *air),
        _asset(
            "F-620", "Clarifier ventilation fan", WATER, FAN, Duty.VFD_AMBIENT, ("vent", 0, 1, 1), *cw_fan, staged=True
        ),
    ]


def catalogue_by_id(catalogue: list[AssetSpec]) -> dict[str, AssetSpec]:
    return {spec.asset_id: spec for spec in catalogue}
