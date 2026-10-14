"""Alert engines: hysteresis, de-duplication per asset and severity, one window at a time.

Machine alerts open after ``open_after`` consecutive windows at or above the limit (index 1.0), escalate to alarm
when the index stays at ``alarm_level`` or the remaining life gets short, and clear only after ``clear_after``
windows below the lower ``clear_level``, so a trend hovering at the limit cannot flap. A recurrence within
``reactivate_within_hours`` of the clear reactivates the same alert instead of opening a duplicate; after a longer
quiet spell it is a new episode with its own alert, and the old one stays in the inbox for its verdict. Windows
that were not scored (stopped, transient, low coverage) hold the state. While the sensor checks suspect one signal
moving alone, a new alert waits (up to ``instrument_hold_windows``) for corroboration or the instrument check
instead of paging a mechanic for what may be a drifting transmitter. Resolving an alert while its condition is
still active suppresses new alerts until the condition clears, so a verdict is not answered by an immediate
duplicate.
"""

from __future__ import annotations

import numpy as np

from ..arrays import BoolArray, FloatArray
from ..config import PipelineConfig
from ..contracts import SIGNALS
from .lifecycle import Alert, AlertEvent, AlertKind, Condition, EventType, Route, Severity, Workflow, alert_id

RUL_DETAIL = "rul"
INDEX_DETAIL = "index"


class MachineAlertEngine:
    def __init__(self, asset_id: str, config: PipelineConfig, model_version: int) -> None:
        self.asset_id = asset_id
        self.config = config
        self.model_version = model_version
        self.alert: Alert | None = None
        self.alerts: list[Alert] = []
        self.above = 0
        self.below = 0
        self.alarm_streak = 0
        self.suppressed = False
        self.held = 0

    def _detach_resolved(self) -> None:
        if self.alert is not None and self.alert.workflow is Workflow.RESOLVED:
            self.suppressed = self.alert.condition is Condition.ACTIVE
            self.alert, self.above, self.below = None, 0, 0

    def _detach_stale(self, at: float) -> None:
        """A cleared alert quiet for longer than the reactivation window ends its episode."""
        alert = self.alert
        if alert is None or alert.condition is not Condition.CLEARED or alert.cleared_at is None:
            return
        if at - alert.cleared_at > self.config.reactivate_within_hours * 3600.0:
            self.alert, self.above, self.below = None, 0, 0

    def _accumulate(self, at: float, index: float, contributions: FloatArray) -> None:
        assert self.alert is not None
        self.alert.last_active_at = at
        self.alert.peak_index = max(self.alert.peak_index, index)
        self.alert.window_count += 1
        for position, signal in enumerate(SIGNALS):
            share = float(contributions[position]) if np.isfinite(contributions[position]) else 0.0
            self.alert.contributions[signal] = self.alert.contributions.get(signal, 0.0) + share

    def _open(self, at: float, index: float, contributions: FloatArray, regime: int) -> None:
        severity = Severity.ALARM if index >= self.config.alarm_level else Severity.WARNING
        self.alert = Alert(
            alert_id(AlertKind.MACHINE, self.asset_id, at),
            self.asset_id,
            AlertKind.MACHINE,
            Route.RELIABILITY,
            severity,
            at,
            at,
            self.model_version,
            regime_at_open=regime,
        )
        self.alert.events.append(AlertEvent(at, EventType.OPENED, severity, INDEX_DETAIL))
        self.alerts.append(self.alert)
        self._accumulate(at, index, contributions)
        self.above, self.below = 0, 0
        self.alarm_streak = 1 if index >= self.config.alarm_level else 0

    def _escalate(self, at: float, detail: str) -> None:
        assert self.alert is not None
        if self.alert.severity is not Severity.ALARM:
            self.alert.severity = Severity.ALARM
            self.alert.events.append(AlertEvent(at, EventType.ESCALATED, Severity.ALARM, detail))

    def held_for_instrument_check(self, suspect: BoolArray) -> bool:
        """While a lone signal is suspect, wait (a bounded time) for corroboration or the instrument check."""
        if not suspect.any():
            self.held = 0
            return False
        self.held += 1
        return self.held <= self.config.instrument_hold_windows

    def step(
        self, at: float, scored: bool, index: float, contributions: FloatArray, regime: int, suspect: BoolArray
    ) -> None:
        self._detach_resolved()
        self._detach_stale(at)
        if not scored or not np.isfinite(index):
            return
        if index >= 1.0 and self.alert is None and self.held_for_instrument_check(suspect):
            return
        above, below = index >= 1.0, index < self.config.clear_level
        if self.suppressed:
            self.below = self.below + 1 if below else 0
            if self.below >= self.config.clear_after:
                self.suppressed, self.below = False, 0
            return
        if self.alert is None:
            self.above = self.above + 1 if above else 0
            if self.above >= self.config.open_after:
                self._open(at, index, contributions, regime)
            return
        self._advance(at, index, contributions, above, below)

    def _advance(self, at: float, index: float, contributions: FloatArray, above: bool, below: bool) -> None:
        alert = self.alert
        assert alert is not None
        if alert.condition is Condition.CLEARED:
            self.above = self.above + 1 if above else 0
            if self.above >= self.config.open_after:
                alert.condition, alert.cleared_at, self.above = Condition.ACTIVE, None, 0
                alert.events.append(AlertEvent(at, EventType.REACTIVATED, alert.severity, INDEX_DETAIL))
                self._accumulate(at, index, contributions)
            return
        if above:
            self._accumulate(at, index, contributions)
        self.alarm_streak = self.alarm_streak + 1 if index >= self.config.alarm_level else 0
        if self.alarm_streak >= self.config.alarm_after:
            self._escalate(at, INDEX_DETAIL)
        self.below = self.below + 1 if below else 0
        if self.below >= self.config.clear_after:
            alert.condition, alert.cleared_at, self.below = Condition.CLEARED, at, 0
            alert.events.append(AlertEvent(at, EventType.CLEARED, alert.severity))

    def note_rul(self, at: float, p10_hours: float | None) -> None:
        self._detach_resolved()
        if self.alert is None or p10_hours is None or not np.isfinite(p10_hours):
            return
        self.alert.rul_p10_hours = p10_hours
        if self.alert.condition is Condition.ACTIVE and p10_hours < self.config.rul_alarm_hours:
            self._escalate(at, RUL_DETAIL)
