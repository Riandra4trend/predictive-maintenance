"""Request bodies and query vocabulary validated at the HTTP boundary."""

from __future__ import annotations

from enum import StrEnum

from asset_health.alerts.lifecycle import Verdict
from pydantic import BaseModel, ConfigDict, Field

ASSET_ID = r"^[A-Z]{1,4}-[A-Z0-9]{1,8}$"
ALERT_ID = r"^(MA|SA)-\d{6}-\d{4}-[A-Z0-9]{1,12}(-[A-Z]{3})?$"


class AlertStatus(StrEnum):
    ACTIVE = "active"
    NEW = "new"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"
    ALL = "all"


class AlertKindFilter(StrEnum):
    MACHINE = "machine"
    SENSOR = "sensor"
    ALL = "all"


class AcknowledgeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    by: str = Field(min_length=2, max_length=60)


class ResolveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    by: str = Field(min_length=2, max_length=60)
    verdict: Verdict
    finding: str | None = Field(default=None, max_length=280)
    note: str | None = Field(default=None, max_length=500)
