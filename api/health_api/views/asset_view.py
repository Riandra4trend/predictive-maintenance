"""One asset: its card, latest window explained by signal, recent alerts, sensor health and remaining life."""

from __future__ import annotations

from typing import Any

from asset_health.contracts import SIGNALS
from asset_health.detection.regimes import regime_name
from asset_health.quality.status import status_name
from asset_health.storage.alerts_repo import list_alerts
from asset_health.storage.assets_repo import plant_facts, rul_of
from asset_health.storage.warehouse import Warehouse
from asset_health.storage.windows_repo import latest_windows, running_share

from .common import as_of_ms, asset_row, finite
from .overview import asset_state

RECENT_ALERTS = 20
DUTY_MS = 7 * 86_400_000
EXPLAINED = {0: None, 1: "level", 2: "relationship"}


def _latest(window: dict[str, Any] | None) -> dict[str, Any] | None:
    if window is None:
        return None
    return {
        "start": int(window["start_ms"]),
        "regime": regime_name(int(window["regime"])),
        "running_fraction": finite(window["running_fraction"]),
        "scored": bool(window["scored"]),
        "anomaly_index": finite(window["anomaly_index"]),
        "forest_index": finite(window["forest_index"]),
        "pca_index": finite(window["pca_index"]),
        "explained_by": EXPLAINED.get(int(window["explained_by"] or 0)),
        "signals": [
            {
                "signal": str(signal),
                "status": str(status_name(int(window[f"s_{signal}"] or 0))),
                "coverage": finite(window[f"v_{signal}"]),
                "mean": finite(window[f"m_{signal}"]),
                "contribution": finite(window[f"c_{signal}"]),
            }
            for signal in SIGNALS
        ],
        "ambient": finite(window["ambient"]),
        "health_index": finite(window["hi"]),
    }


def asset_detail(warehouse: Warehouse, asset_id: str) -> dict[str, Any]:
    row = asset_row(warehouse, asset_id)
    profile = row["profile"]
    now_ms = as_of_ms(plant_facts(warehouse))
    window = next((item for item in latest_windows(warehouse) if item["asset_id"] == asset_id), None)
    alerts = list_alerts(warehouse, "asset_id = ?", [asset_id], RECENT_ALERTS)
    unresolved = [alert for alert in alerts if alert["workflow"] != "resolved"]
    machine = next((alert for alert in unresolved if alert["kind"] == "machine"), None)
    sensor = [alert for alert in unresolved if alert["kind"] == "sensor"]
    units = {signal: details["unit"] for signal, details in profile["signals"].items()}
    return {
        "asset": {
            "asset_id": asset_id,
            "name": row["name"],
            "area": row["area"],
            "asset_type": row["asset_type"],
            "rated_current": profile["rated_current"],
            "rated_flow": profile["rated_flow"],
            "vibration_limit": profile["vib_limit"],
            "units": units,
        },
        "state": asset_state(window, machine, sensor, now_ms),
        "as_of": now_ms,
        "latest": _latest(window),
        "model": row["model"],
        "duty_fraction_7d": running_share(warehouse, asset_id, now_ms - DUTY_MS),
        "alerts": alerts,
        "rul": rul_summary(rul_of(warehouse, asset_id)),
    }


def rul_summary(payload: dict[str, Any] | None) -> dict[str, Any] | None:
    if payload is None:
        return None
    keys = ("status", "as_of", "onset_at", "p10", "p50", "p90", "hi_now", "limit", "baseline", "duty_fraction", "r2")
    return {key: payload.get(key) for key in keys}


def rul_detail(warehouse: Warehouse, asset_id: str) -> dict[str, Any]:
    row = asset_row(warehouse, asset_id)
    payload = rul_of(warehouse, asset_id)
    if payload is None:
        return {"asset_id": asset_id, "name": row["name"], "status": "unavailable"}
    return {
        "asset_id": asset_id,
        "name": row["name"],
        "unit": row["profile"]["signals"]["vibration_rms"]["unit"],
        **payload,
    }
