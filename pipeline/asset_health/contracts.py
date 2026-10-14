"""The data contract the pipeline accepts: signal keys, asset profiles and telemetry readings.

These are the pipeline's own definitions, so the pipeline does not depend on where readings come from. In a
plant the asset profiles come from the asset register and the instrument index; in this prototype the demo
adapter builds them from the simulator's catalogue, and a test keeps the two vocabularies equal.
"""

from __future__ import annotations

import math
from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Signal(StrEnum):
    VIBRATION = "vibration_rms"
    BEARING_TEMP = "bearing_temp"
    MOTOR_CURRENT = "motor_current"
    DISCHARGE_PRESSURE = "discharge_pressure"
    FLOW = "flow"


SIGNALS: tuple[Signal, ...] = tuple(Signal)
SIGNAL_INDEX: dict[Signal, int] = {signal: index for index, signal in enumerate(SIGNALS)}
AMBIENT_SIGNAL = "ambient_temp"
SITE_ASSET_ID = "SITE"
ASSET_ID_PATTERN = r"^[A-Z]{1,4}-[A-Z0-9]{1,8}$"


class SignalProfile(BaseModel):
    """One instrument: engineering range, resolution, noise floor and whether a range rail is normal at rest."""

    model_config = ConfigDict(frozen=True)

    unit: str
    low: float
    high: float
    resolution: float
    noise_floor: float
    rail_ok_when_stopped: bool


class AssetProfile(BaseModel):
    model_config = ConfigDict(frozen=True)

    asset_id: str
    name: str
    area: str
    asset_type: str
    rated_current: float
    rated_flow: float
    vib_limit: float
    vib_background: float
    signals: dict[Signal, SignalProfile]


class Reading(BaseModel):
    """One tag sample. ``ts`` must carry a time zone; ``quality`` is 0 good, 1 uncertain, 2 bad."""

    model_config = ConfigDict(frozen=True)

    asset_id: str = Field(pattern=r"^(SITE|[A-Z]{1,4}-[A-Z0-9]{1,8})$")
    signal: str
    ts: datetime
    value: float
    quality: int = Field(default=0, ge=0, le=2)

    @field_validator("signal")
    @classmethod
    def _known_signal(cls, value: str) -> str:
        if value != AMBIENT_SIGNAL and value not in {str(signal) for signal in SIGNALS}:
            raise ValueError("unknown signal")
        return value

    @field_validator("ts")
    @classmethod
    def _aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("timestamp needs a time zone")
        return value

    @field_validator("value")
    @classmethod
    def _finite(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("value must be finite")
        return value


class BatchIngestRequest(BaseModel):
    readings: list[Reading] = Field(min_length=1, max_length=50_000)


class BatchIngestResult(BaseModel):
    received: int
    accepted: int
    duplicates: int
    unknown_assets: int
    days: list[str]
