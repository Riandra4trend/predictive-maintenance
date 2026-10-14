"""The plant overview: every asset's state, latest score, recent trend and remaining life, grouped by area."""

from __future__ import annotations

from typing import Any

import numpy as np
from asset_health.contracts import SIGNALS
from asset_health.detection.regimes import STOPPED, regime_name
from asset_health.quality.status import ALERTING_CODES, status_name
from asset_health.storage.alerts_repo import list_alerts
from asset_health.storage.assets_repo import all_rul, assets, plant_facts
from asset_health.storage.warehouse import Warehouse
from asset_health.storage.windows_repo import index_trend, latest_windows

from .common import as_of_ms, finite, top_signal

TREND_HOURS = 72
STALE_MS = 2 * 3600 * 1000
STATE_RANK = {"alarm": 0, "warning": 1, "advisory": 2, "healthy": 3, "stopped": 4, "no_data": 5}


def _sensor_issues(window: dict[str, Any] | None) -> list[dict[str, str]]:
    if window is None:
        return []
    issues = []
    for signal in SIGNALS:
        code = window.get(f"s_{signal}")
        if code is not None and int(code) in ALERTING_CODES:
            issues.append({"signal": str(signal), "status": str(status_name(int(code)))})
    return issues


def asset_state(
    window: dict[str, Any] | None, machine: dict[str, Any] | None, sensor: list[dict[str, Any]], now_ms: int
) -> str:
    if machine is not None and machine["condition"] == "active":
        return str(machine["severity"])
    if any(alert["condition"] == "active" for alert in sensor):
        return "advisory"
    if window is None or now_ms - int(window["start_ms"]) > STALE_MS:
        return "no_data"
    return "stopped" if int(window["regime"]) == STOPPED else "healthy"


def _trend(columns: dict[str, np.ndarray], asset_id: str, start_ms: int, width_ms: int, count: int) -> list[Any]:
    out: list[float | None] = [None] * count
    if not columns:
        return out
    chosen = columns["asset_id"] == asset_id
    for start, value in zip(columns["start_ms"][chosen], columns["anomaly_index"][chosen], strict=True):
        slot = int((int(start) - start_ms) // width_ms)
        if 0 <= slot < count:
            out[slot] = finite(float(value))
    return out


def _rul(payload: dict[str, Any] | None) -> dict[str, Any] | None:
    if not payload or payload.get("status") != "ok":
        return None
    return {key: payload.get(key) for key in ("p10", "p50", "p90", "duty_fraction", "hi_now", "limit")}


def _tile(
    row: dict[str, Any],
    window: dict[str, Any] | None,
    alerts: list[dict[str, Any]],
    trend: list[Any],
    rul: dict[str, Any] | None,
    now_ms: int,
) -> dict[str, Any]:
    machine = next((a for a in alerts if a["kind"] == "machine"), None)
    sensor = [a for a in alerts if a["kind"] == "sensor"]
    state = asset_state(window, machine, sensor, now_ms)
    headline = machine or (sensor[0] if sensor else None)
    usable = sum(int(window.get(f"s_{signal}") or 0) in (0, 2) for signal in SIGNALS) if window else 0
    return {
        "asset_id": row["asset_id"],
        "name": row["name"],
        "area": row["area"],
        "asset_type": row["asset_type"],
        "state": state,
        "regime": regime_name(int(window["regime"])) if window else None,
        "anomaly_index": finite(window.get("anomaly_index")) if window else None,
        "top_signal": top_signal(machine["contributions"]) if machine else None,
        "trend": trend,
        "rul": _rul(rul),
        "model_version": row["model_version"],
        "open_alert": {
            "alert_id": headline["alert_id"],
            "severity": headline["severity"],
            "kind": headline["kind"],
            "workflow": headline["workflow"],
        }
        if headline
        else None,
        "sensor_issues": _sensor_issues(window),
        "signals_usable": usable,
    }


def plant_overview(warehouse: Warehouse) -> dict[str, Any]:
    facts = plant_facts(warehouse)
    now_ms = as_of_ms(facts)
    width_ms = int(facts.get("window_seconds", "1800")) * 1000
    count = TREND_HOURS * 3600 * 1000 // width_ms
    start_ms = now_ms - count * width_ms
    windows = {str(row["asset_id"]): row for row in latest_windows(warehouse)}
    open_alerts = list_alerts(warehouse, "workflow <> 'resolved'", limit=1000)
    trend_columns, ruls = index_trend(warehouse, start_ms), all_rul(warehouse)
    tiles = []
    for row in assets(warehouse):
        asset_id = str(row["asset_id"])
        alerts = [a for a in open_alerts if a["asset_id"] == asset_id]
        trend = _trend(trend_columns, asset_id, start_ms, width_ms, count)
        tiles.append(_tile(row, windows.get(asset_id), alerts, trend, ruls.get(asset_id), now_ms))
    areas: dict[str, list[dict[str, Any]]] = {}
    for tile in tiles:
        areas.setdefault(str(tile["area"]), []).append(tile)
    counts = {state: sum(tile["state"] == state for tile in tiles) for state in STATE_RANK}
    return {
        "site": {
            "id": facts.get("site_id"),
            "name": facts.get("site_name"),
            "time_zone": facts.get("time_zone"),
            "synthetic": facts.get("synthetic") == "true",
        },
        "as_of": now_ms,
        "trend_start": start_ms,
        "window_minutes": width_ms // 60000,
        "kpis": {
            "assets": len(tiles),
            **counts,
            "open_machine_alerts": sum(a["kind"] == "machine" for a in open_alerts),
            "open_sensor_alerts": sum(a["kind"] == "sensor" for a in open_alerts),
            "estimates": sum(tile["rul"] is not None for tile in tiles),
        },
        "areas": [{"name": name, "assets": items} for name, items in areas.items()],
    }
