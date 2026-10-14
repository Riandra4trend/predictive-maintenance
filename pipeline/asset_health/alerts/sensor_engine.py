"""Sensor alerts: one per asset and signal, routed to instrumentation with advisory severity.

A sensor alert opens after ``sensor_open_after`` consecutive windows with a stuck, flatlined, spiking or drifting
status (a confirmed drift opens at once, because the drift check already waited for its evidence) and clears after
``sensor_clear_after`` healthy windows. A gap in the data holds the state, since a missing reading proves nothing.
"""

from __future__ import annotations

import numpy as np

from ..arrays import Int8Array
from ..config import PipelineConfig
from ..contracts import SIGNALS
from ..quality.status import ALERTING_CODES, DRIFT, OK, status_name
from .lifecycle import Alert, AlertEvent, AlertKind, Condition, EventType, Route, Severity, Workflow, alert_id

ALERT_RANK = {str(status_name(code)): code for code in ALERTING_CODES}


class SensorAlertEngine:
    def __init__(self, asset_id: str, config: PipelineConfig, model_version: int) -> None:
        self.asset_id = asset_id
        self.config = config
        self.model_version = model_version
        self.open: list[Alert | None] = [None] * len(SIGNALS)
        self.alerts: list[Alert] = []
        self.bad = np.zeros(len(SIGNALS), dtype=np.int64)
        self.good = np.zeros(len(SIGNALS), dtype=np.int64)
        self.suppressed = np.zeros(len(SIGNALS), dtype=np.bool_)

    def _detach(self, position: int) -> None:
        alert = self.open[position]
        if alert is not None and alert.workflow is Workflow.RESOLVED:
            self.suppressed[position] = alert.condition is Condition.ACTIVE
            self.open[position] = None
            self.bad[position] = 0

    def step(self, at: float, status: Int8Array) -> None:
        for position, signal in enumerate(SIGNALS):
            self._detach(position)
            code = int(status[position])
            if code in ALERTING_CODES:
                self.bad[position] += 1
                self.good[position] = 0
            elif code == OK:
                self.good[position] += 1
                self.bad[position] = 0
            self._advance(position, signal, code, at)

    def _advance(self, position: int, signal: str, code: int, at: float) -> None:
        needed = 1 if code == DRIFT else self.config.sensor_open_after
        if self.suppressed[position]:
            if self.good[position] >= self.config.sensor_clear_after:
                self.suppressed[position] = False
            return
        alert = self.open[position]
        if alert is None:
            if code in ALERTING_CODES and self.bad[position] >= needed:
                alert = Alert(
                    alert_id(AlertKind.SENSOR, self.asset_id, at, signal),
                    self.asset_id,
                    AlertKind.SENSOR,
                    Route.INSTRUMENTATION,
                    Severity.ADVISORY,
                    at,
                    at,
                    self.model_version,
                    signal=signal,
                    sensor_status=status_name(code),
                )
                alert.events.append(AlertEvent(at, EventType.OPENED, Severity.ADVISORY, status_name(code)))
                alert.window_count = 1
                self.open[position] = alert
                self.alerts.append(alert)
            return
        if code in ALERTING_CODES:
            alert.last_active_at = at
            alert.window_count += 1
            if code > ALERT_RANK.get(alert.sensor_status or "", 0):
                alert.sensor_status = status_name(code)
            if alert.condition is Condition.CLEARED and self.bad[position] >= needed:
                alert.condition, alert.cleared_at = Condition.ACTIVE, None
                alert.events.append(AlertEvent(at, EventType.REACTIVATED, Severity.ADVISORY, status_name(code)))
        elif alert.condition is Condition.ACTIVE and self.good[position] >= self.config.sensor_clear_after:
            alert.condition, alert.cleared_at = Condition.CLEARED, at
            alert.events.append(AlertEvent(at, EventType.CLEARED, Severity.ADVISORY))
