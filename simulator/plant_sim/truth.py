"""Ground truth of injected faults, recorded by the simulator so the pipeline can be evaluated against it."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class FaultCategory(StrEnum):
    MACHINE = "machine"
    SENSOR = "sensor"


class MachineFault(StrEnum):
    BEARING_WEAR = "bearing_wear"
    CAVITATION = "cavitation"
    MISALIGNMENT = "misalignment"


class SensorFault(StrEnum):
    STUCK = "stuck"
    FLATLINE = "flatline"
    DRIFT = "drift"
    SPIKES = "spikes"


class FaultEpisode(BaseModel):
    """One injected fault. Times are UTC epoch seconds; ``end`` is the repair time or the end of the run.

    For bearing wear, ``failure_at`` is when the damage reaches the vibration limit (``None`` when that happens
    after the run ends) and ``rul_hours_at_end`` is the running time still left at the end of the run.
    """

    model_config = ConfigDict(frozen=True)

    asset_id: str
    category: FaultCategory
    fault: str
    signal: str | None = None
    start: float
    end: float
    repaired: bool = False
    failure_at: float | None = None
    life_hours: float | None = None
    rul_hours_at_end: float | None = None
