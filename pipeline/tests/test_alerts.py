from __future__ import annotations

import numpy as np
import pytest
from asset_health.alerts.engine import MachineAlertEngine
from asset_health.alerts.lifecycle import Condition, Severity, Verdict, Workflow, acknowledge, resolve
from asset_health.alerts.sensor_engine import SensorAlertEngine
from asset_health.errors import AlertTransitionError
from asset_health.quality.status import DRIFT, GAP, OK, STUCK
from pipe_helpers import CONFIG, ORIGIN

STEP = CONFIG.window_seconds
VIB_FIRST = np.array([0.7, 0.2, 0.1, 0.0, 0.0])
QUIET = np.zeros(5, dtype=bool)


def _feed(engine: MachineAlertEngine, indices: list[float], start: int = 0, suspect: np.ndarray = QUIET) -> None:
    for offset, index in enumerate(indices):
        engine.step(ORIGIN + (start + offset) * STEP, True, index, VIB_FIRST, 1, suspect)


def test_an_alert_opens_only_after_consecutive_windows_above_the_limit():
    engine = MachineAlertEngine("P-900", CONFIG, 1)
    _feed(engine, [1.4, 0.3, 1.2, 0.5, 1.1, 0.4])
    assert engine.alerts == []
    _feed(engine, [1.3, 1.5], start=6)
    assert len(engine.alerts) == 1
    alert = engine.alerts[0]
    assert alert.opened_at == ORIGIN + 7 * STEP
    assert alert.severity is Severity.WARNING
    assert alert.top_signals()[0] == "vibration_rms"


def test_hovering_at_the_limit_does_not_flap():
    engine = MachineAlertEngine("P-900", CONFIG, 1)
    _feed(engine, [1.2, 1.2] + [0.95, 1.05] * 20)
    assert len(engine.alerts) == 1
    assert engine.alerts[0].condition is Condition.ACTIVE


def test_a_recurrence_reactivates_the_unresolved_alert_instead_of_duplicating_it():
    engine = MachineAlertEngine("P-900", CONFIG, 1)
    _feed(engine, [1.2, 1.3, 0.5, 0.5, 0.5, 0.5, 0.4, 1.4, 1.5])
    assert len(engine.alerts) == 1
    events = [event.event for event in engine.alerts[0].events]
    assert events == ["opened", "cleared", "reactivated"]


def test_a_recurrence_after_a_long_quiet_spell_opens_a_new_alert():
    engine = MachineAlertEngine("P-900", CONFIG, 1)
    _feed(engine, [1.2, 1.3, 0.5, 0.5, 0.5, 0.5])
    quiet = int(CONFIG.reactivate_within_hours * 3600 / STEP) + 2
    _feed(engine, [0.3] * quiet, start=6)
    _feed(engine, [1.4, 1.5], start=6 + quiet)
    assert len(engine.alerts) == 2
    first, second = engine.alerts
    assert first.condition is Condition.CLEARED
    assert first.workflow is Workflow.NEW
    assert second.condition is Condition.ACTIVE
    assert [event.event for event in second.events] == ["opened"]


def test_unscored_windows_hold_the_state():
    engine = MachineAlertEngine("P-900", CONFIG, 1)
    _feed(engine, [1.3])
    engine.step(ORIGIN + STEP, False, float("nan"), VIB_FIRST, -1, QUIET)
    _feed(engine, [1.4], start=2)
    assert len(engine.alerts) == 1


def test_severity_escalates_on_a_high_index_or_a_short_remaining_life():
    high = MachineAlertEngine("P-900", CONFIG, 1)
    _feed(high, [1.2, 1.3, 2.5, 2.6])
    assert high.alerts[0].severity is Severity.ALARM
    short = MachineAlertEngine("P-900", CONFIG, 1)
    _feed(short, [1.2, 1.3])
    short.note_rul(ORIGIN + 3 * STEP, 40.0)
    assert short.alerts[0].severity is Severity.ALARM
    assert short.alerts[0].events[-1].detail == "rul"


def test_a_suspect_lone_signal_holds_a_new_alert_for_a_bounded_time():
    engine = MachineAlertEngine("P-900", CONFIG, 1)
    suspect = np.array([False, True, False, False, False])
    _feed(engine, [1.5] * CONFIG.instrument_hold_windows, suspect=suspect)
    assert engine.alerts == []
    _feed(engine, [1.5, 1.5, 1.5], start=CONFIG.instrument_hold_windows, suspect=suspect)
    assert len(engine.alerts) == 1


def test_resolving_while_active_suppresses_a_duplicate_until_the_condition_clears():
    engine = MachineAlertEngine("P-900", CONFIG, 1)
    _feed(engine, [1.2, 1.3])
    resolve(engine.alerts[0], Verdict.CONFIRMED_FAULT, "Rudi H.", ORIGIN + 2 * STEP, "Bearing replaced")
    _feed(engine, [1.4, 1.5, 1.6], start=3)
    assert len(engine.alerts) == 1
    _feed(engine, [0.3, 0.3, 0.3, 0.3, 1.3, 1.4], start=6)
    assert len(engine.alerts) == 2


def test_technician_transitions_and_their_guards():
    engine = MachineAlertEngine("P-900", CONFIG, 1)
    _feed(engine, [1.2, 1.3])
    alert = engine.alerts[0]
    acknowledge(alert, "Sari W.", ORIGIN + 3 * STEP)
    assert alert.workflow is Workflow.ACKNOWLEDGED
    with pytest.raises(AlertTransitionError):
        acknowledge(alert, "Sari W.", ORIGIN + 4 * STEP)
    resolve(alert, Verdict.FALSE_ALARM, "Sari W.", ORIGIN + 5 * STEP, None, "Nothing found")
    with pytest.raises(AlertTransitionError):
        resolve(alert, Verdict.CONFIRMED_FAULT, "Sari W.", ORIGIN + 6 * STEP)
    assert [event.event for event in alert.events][-2:] == ["acknowledged", "resolved"]


def test_sensor_alerts_open_clear_and_reject_machine_verdicts():
    engine = SensorAlertEngine("P-900", CONFIG, 1)
    statuses = [[OK, STUCK, OK, OK, OK]] * 3 + [[OK, GAP, OK, OK, OK]] + [[OK, OK, OK, OK, DRIFT]] + [[OK] * 5] * 5
    for offset, status in enumerate(statuses):
        engine.step(ORIGIN + offset * STEP, np.array(status, dtype=np.int8))
    stuck, drift = engine.alerts
    assert stuck.signal == "bearing_temp"
    assert stuck.sensor_status == "stuck"
    assert stuck.opened_at == ORIGIN + STEP
    assert stuck.condition is Condition.CLEARED
    assert drift.signal == "flow"
    assert drift.opened_at == ORIGIN + 4 * STEP
    with pytest.raises(AlertTransitionError):
        resolve(stuck, Verdict.CONFIRMED_FAULT, "Yoga T.", ORIGIN + 20 * STEP)
    resolve(stuck, Verdict.SENSOR_FAULT, "Yoga T.", ORIGIN + 20 * STEP, "Module replaced")
    assert stuck.workflow is Workflow.RESOLVED
