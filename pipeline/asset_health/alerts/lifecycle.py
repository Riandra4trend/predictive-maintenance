"""Alerts and the technician side of their lifecycle.

An alert has two independent states, as alarm management practice keeps them: the *condition* (active, or cleared
because the evidence went back to normal) and the *workflow* (new, acknowledged, resolved). The engine moves the
condition; only a technician acknowledges or resolves, and a resolution records the verdict that precision is
tracked on. Machine alerts go to the reliability team, sensor alerts to instrumentation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from enum import StrEnum

from ..errors import AlertTransitionError

WIB = timedelta(hours=7)
SIGNAL_CODE = {
    "vibration_rms": "VIB",
    "bearing_temp": "TMP",
    "motor_current": "CUR",
    "discharge_pressure": "PRS",
    "flow": "FLW",
}


class AlertKind(StrEnum):
    MACHINE = "machine"
    SENSOR = "sensor"


class Severity(StrEnum):
    ADVISORY = "advisory"
    WARNING = "warning"
    ALARM = "alarm"


class Condition(StrEnum):
    ACTIVE = "active"
    CLEARED = "cleared"


class Workflow(StrEnum):
    NEW = "new"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"


class Verdict(StrEnum):
    CONFIRMED_FAULT = "confirmed_fault"
    FALSE_ALARM = "false_alarm"
    SENSOR_FAULT = "sensor_fault"


class Route(StrEnum):
    RELIABILITY = "reliability"
    INSTRUMENTATION = "instrumentation"


class EventType(StrEnum):
    OPENED = "opened"
    ESCALATED = "escalated"
    CLEARED = "cleared"
    REACTIVATED = "reactivated"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"


VERDICTS_BY_KIND: dict[AlertKind, frozenset[Verdict]] = {
    AlertKind.MACHINE: frozenset(Verdict),
    AlertKind.SENSOR: frozenset({Verdict.SENSOR_FAULT, Verdict.FALSE_ALARM}),
}


@dataclass
class AlertEvent:
    at: float
    event: EventType
    severity: Severity
    detail: str = ""


@dataclass
class Alert:
    alert_id: str
    asset_id: str
    kind: AlertKind
    route: Route
    severity: Severity
    opened_at: float
    last_active_at: float
    model_version: int
    regime_at_open: int = 0
    signal: str | None = None
    sensor_status: str | None = None
    condition: Condition = Condition.ACTIVE
    workflow: Workflow = Workflow.NEW
    peak_index: float = 0.0
    window_count: int = 0
    contributions: dict[str, float] = field(default_factory=dict)
    cleared_at: float | None = None
    acknowledged_at: float | None = None
    acknowledged_by: str | None = None
    resolved_at: float | None = None
    resolved_by: str | None = None
    verdict: Verdict | None = None
    finding: str | None = None
    note: str | None = None
    rul_p10_hours: float | None = None
    events: list[AlertEvent] = field(default_factory=list)

    def top_signals(self, count: int = 3) -> list[str]:
        ranked = sorted(self.contributions.items(), key=lambda item: item[1], reverse=True)
        return [name for name, share in ranked[:count] if share > 0]

    def shares(self) -> dict[str, float]:
        total = sum(self.contributions.values())
        return {name: value / total for name, value in self.contributions.items()} if total > 0 else {}


def alert_id(kind: AlertKind, asset_id: str, opened_at: float, signal: str | None = None) -> str:
    stamp = (datetime.fromtimestamp(opened_at, tz=UTC) + WIB).strftime("%y%m%d-%H%M")
    prefix = "MA" if kind is AlertKind.MACHINE else "SA"
    suffix = f"-{SIGNAL_CODE.get(signal or '', 'SIG')}" if kind is AlertKind.SENSOR else ""
    return f"{prefix}-{stamp}-{asset_id.replace('-', '')}{suffix}"


def acknowledge(alert: Alert, by: str, at: float) -> None:
    if alert.workflow is not Workflow.NEW:
        raise AlertTransitionError(
            "alert is not waiting for acknowledgement", {"alert_id": alert.alert_id, "workflow": alert.workflow}
        )
    alert.workflow = Workflow.ACKNOWLEDGED
    alert.acknowledged_at, alert.acknowledged_by = at, by
    alert.events.append(AlertEvent(at, EventType.ACKNOWLEDGED, alert.severity))


def resolve(
    alert: Alert, verdict: Verdict, by: str, at: float, finding: str | None = None, note: str | None = None
) -> None:
    if alert.workflow is Workflow.RESOLVED:
        raise AlertTransitionError("alert is already resolved", {"alert_id": alert.alert_id})
    if verdict not in VERDICTS_BY_KIND[alert.kind]:
        raise AlertTransitionError(
            "verdict does not apply to this kind of alert",
            {"alert_id": alert.alert_id, "verdict": verdict, "kind": alert.kind},
        )
    if alert.acknowledged_at is None:
        alert.acknowledged_at, alert.acknowledged_by = at, by
    alert.workflow = Workflow.RESOLVED
    alert.resolved_at, alert.resolved_by = at, by
    alert.verdict, alert.finding, alert.note = verdict, finding, note
    alert.events.append(AlertEvent(at, EventType.RESOLVED, alert.severity, str(verdict)))
