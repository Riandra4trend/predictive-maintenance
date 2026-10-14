from __future__ import annotations

from datetime import UTC, datetime

import numpy as np
from asset_health.alerts.feedback import baseline_mask, precision_by_model, precision_by_week, week_start_ms

DAY_MS = 86_400_000
MONDAY_WIB = int(datetime(2026, 9, 13, 17, tzinfo=UTC).timestamp() * 1000)


def _alert(
    opened_days: float,
    verdict: str | None,
    version: int = 1,
    resolved_days: float | None = None,
    asset_id: str = "P-900",
) -> dict[str, object]:
    resolved = None if resolved_days is None else MONDAY_WIB + resolved_days * DAY_MS
    return {
        "asset_id": asset_id,
        "opened_at": MONDAY_WIB + opened_days * DAY_MS,
        "verdict": verdict,
        "model_version": version,
        "resolved_at": resolved,
        "cleared_at": resolved,
    }


def test_weeks_start_on_monday_midnight_wib():
    assert week_start_ms(MONDAY_WIB + 3.5 * DAY_MS) == MONDAY_WIB
    assert week_start_ms(MONDAY_WIB - 1) == MONDAY_WIB - 7 * DAY_MS


def test_precision_counts_confirmed_faults_against_false_and_sensor_verdicts():
    alerts = [
        _alert(0.5, "confirmed_fault"),
        _alert(1.0, "false_alarm"),
        _alert(2.0, "confirmed_fault"),
        _alert(8.0, "sensor_fault", version=2),
        _alert(9.0, "confirmed_fault", version=2),
        _alert(9.5, None, 2),
    ]
    weeks = precision_by_week(alerts)
    assert [week["precision"] for week in weeks] == [2 / 3, 1 / 2]
    assert weeks[1]["unresolved"] == 1
    assert weeks[1]["cumulative_precision"] == 3 / 5
    models = precision_by_model(alerts)
    assert [(m["model_version"], m["confirmed"]) for m in models] == [(1, 2), (2, 1)]


def test_the_baseline_keeps_out_faults_and_admits_false_alarms_after_follow_up():
    starts = MONDAY_WIB + np.arange(0, 30 * 48) * 1_800_000.0
    alerts = [
        _alert(2.0, "confirmed_fault", resolved_days=3.0),
        _alert(5.0, "false_alarm", resolved_days=5.5),
        _alert(24.0, "false_alarm", resolved_days=24.5),
        _alert(26.0, None),
        _alert(27.0, "confirmed_fault", resolved_days=27.5, asset_id="P-901"),
    ]
    keep = baseline_mask(starts, "P-900", alerts, MONDAY_WIB + 30 * DAY_MS, 1_800_000.0)
    day = (starts - MONDAY_WIB) / DAY_MS
    assert not keep[(day > 2.1) & (day < 2.9)].any()
    assert keep[(day > 5.1) & (day < 5.4)].all()
    assert not keep[(day > 24.1) & (day < 24.4)].any()
    assert not keep[day > 26.1].any()
    assert keep[(day > 10) & (day < 23)].all()


def test_a_false_alarm_followed_by_a_confirmed_fault_stays_out():
    starts = MONDAY_WIB + np.arange(0, 20 * 48) * 1_800_000.0
    alerts = [_alert(2.0, "false_alarm", resolved_days=2.5), _alert(6.0, "confirmed_fault", resolved_days=7.0)]
    keep = baseline_mask(starts, "P-900", alerts, MONDAY_WIB + 20 * DAY_MS, 1_800_000.0)
    day = (starts - MONDAY_WIB) / DAY_MS
    assert not keep[(day > 2.1) & (day < 2.4)].any()
