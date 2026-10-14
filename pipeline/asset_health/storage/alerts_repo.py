"""Alerts and their event timelines. An alert is written whole (upsert) together with its events."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

from ..alerts.lifecycle import Alert
from .warehouse import Warehouse

ALERT_FIELDS = (
    "alert_id, asset_id, kind, route, severity, condition, workflow, signal, sensor_status, opened_at, last_active_at, "
    "cleared_at, acknowledged_at, acknowledged_by, resolved_at, resolved_by, verdict, finding, note, peak_index, "
    "window_count, regime_at_open, contributions, model_version, rul_p10_hours"
)
TIME_FIELDS = ("opened_at", "last_active_at", "cleared_at", "acknowledged_at", "resolved_at")
SELECT_ALERT = (
    "SELECT alert_id, asset_id, kind, route, severity, condition, workflow, signal, sensor_status, "
    + ", ".join(f"epoch_ms({name}) AS {name}" for name in TIME_FIELDS)
    + ", acknowledged_by, resolved_by, verdict, finding, note, peak_index, window_count, regime_at_open, "
    "contributions, model_version, rul_p10_hours FROM alerts"
)


def _time(epoch_seconds: float | None) -> datetime | None:
    if epoch_seconds is None:
        return None
    return datetime.fromtimestamp(epoch_seconds, tz=UTC).replace(tzinfo=None)


def _values(alert: Alert) -> list[Any]:
    return [
        alert.alert_id,
        alert.asset_id,
        str(alert.kind),
        str(alert.route),
        str(alert.severity),
        str(alert.condition),
        str(alert.workflow),
        alert.signal,
        alert.sensor_status,
        _time(alert.opened_at),
        _time(alert.last_active_at),
        _time(alert.cleared_at),
        _time(alert.acknowledged_at),
        alert.acknowledged_by,
        _time(alert.resolved_at),
        alert.resolved_by,
        str(alert.verdict) if alert.verdict else None,
        alert.finding,
        alert.note,
        alert.peak_index,
        alert.window_count,
        alert.regime_at_open,
        json.dumps(alert.shares()),
        alert.model_version,
        alert.rul_p10_hours,
    ]


def save_alerts(warehouse: Warehouse, alerts: list[Alert]) -> None:
    if not alerts:
        return
    with warehouse.session() as connection:
        placeholders = ", ".join("?" for _ in ALERT_FIELDS.split(","))
        connection.executemany(
            f"INSERT OR REPLACE INTO alerts ({ALERT_FIELDS}) VALUES ({placeholders})",
            [_values(alert) for alert in alerts],
        )
        ids = [alert.alert_id for alert in alerts]
        connection.execute(f"DELETE FROM alert_events WHERE alert_id IN ({', '.join('?' for _ in ids)})", ids)
        events = [
            [alert.alert_id, _time(e.at), str(e.event), str(e.severity), e.detail]
            for alert in alerts
            for e in alert.events
        ]
        if events:
            connection.executemany("INSERT INTO alert_events VALUES (?, ?, ?, ?, ?)", events)


def _decode(row: dict[str, Any]) -> dict[str, Any]:
    row["contributions"] = json.loads(row["contributions"]) if row.get("contributions") else {}
    return row


def list_alerts(
    warehouse: Warehouse, where: str = "TRUE", parameters: list[Any] | None = None, limit: int = 500
) -> list[dict[str, Any]]:
    rows = warehouse.rows(f"{SELECT_ALERT} WHERE {where} ORDER BY opened_at DESC LIMIT {int(limit)}", parameters)
    return [_decode(row) for row in rows]


def get_alert(warehouse: Warehouse, alert_id: str) -> dict[str, Any] | None:
    rows = list_alerts(warehouse, "alert_id = ?", [alert_id], 1)
    if not rows:
        return None
    rows[0]["events"] = warehouse.rows(
        "SELECT epoch_ms(occurred_at) AS at, event, severity, detail FROM alert_events WHERE alert_id = ? "
        "ORDER BY occurred_at",
        [alert_id],
    )
    return rows[0]


def alert_counts(warehouse: Warehouse) -> list[dict[str, Any]]:
    return warehouse.rows(
        "SELECT kind, severity, workflow, condition, count(*) AS n FROM alerts GROUP BY ALL ORDER BY ALL"
    )
