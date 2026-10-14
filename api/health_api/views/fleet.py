"""Fleet-wide views: the sensor health matrix, technician precision over time and the work-order export."""

from __future__ import annotations

import csv
import io
from datetime import UTC, datetime, timedelta
from typing import Any

from asset_health.alerts.feedback import precision_by_model, precision_by_week
from asset_health.contracts import SIGNALS
from asset_health.quality.status import status_name
from asset_health.storage.alerts_repo import list_alerts
from asset_health.storage.assets_repo import assets, plant_facts
from asset_health.storage.warehouse import Warehouse
from asset_health.storage.windows_repo import latest_windows

from .. import messages
from .common import as_of_ms, finite

WIB = timedelta(hours=7)
DUE_HOURS = {"alarm": 24.0, "warning": 168.0, "advisory": 72.0}


def sensor_matrix(warehouse: Warehouse) -> dict[str, Any]:
    windows = {str(row["asset_id"]): row for row in latest_windows(warehouse)}
    rows = []
    for asset in assets(warehouse):
        window = windows.get(str(asset["asset_id"]))
        cells = [
            {
                "signal": str(signal),
                "status": str(status_name(int(window[f"s_{signal}"] or 0))) if window else "gap",
                "coverage": finite(window[f"v_{signal}"]) if window else None,
            }
            for signal in SIGNALS
        ]
        rows.append({"asset_id": asset["asset_id"], "name": asset["name"], "area": asset["area"], "cells": cells})
    sensor_alerts = list_alerts(warehouse, "kind = 'sensor'", limit=200)
    return {
        "as_of": as_of_ms(plant_facts(warehouse)),
        "signals": [str(s) for s in SIGNALS],
        "assets": rows,
        "alerts": sensor_alerts,
    }


def precision(warehouse: Warehouse) -> dict[str, Any]:
    machine = list_alerts(warehouse, "kind = 'machine'", limit=5000)
    return {
        "weeks": precision_by_week(machine),
        "models": precision_by_model(machine),
        "resolved": sum(alert["verdict"] is not None for alert in machine),
        "total": len(machine),
    }


def _wib(epoch_ms: float) -> str:
    return (datetime.fromtimestamp(epoch_ms / 1000.0, tz=UTC) + WIB).strftime("%Y-%m-%d %H:%M")


def _description(alert: dict[str, Any]) -> str:
    if alert["kind"] == "machine":
        shares: dict[str, float] = alert["contributions"]
        leading = sorted(shares, key=lambda name: -shares[name])[:3]
        signals = ", ".join(messages.SIGNAL_LABEL.get(name, name) for name in leading)
        return messages.FAULT_DESCRIPTION["machine"].format(signals=signals)
    template = messages.FAULT_DESCRIPTION.get(str(alert["sensor_status"]), messages.FAULT_DESCRIPTION["drift"])
    return template.format(signal=messages.SIGNAL_LABEL.get(str(alert["signal"]), str(alert["signal"])))


def work_orders_csv(warehouse: Warehouse) -> str:
    names = {str(row["asset_id"]): row for row in assets(warehouse)}
    alerts = list_alerts(warehouse, "workflow <> 'resolved'", limit=1000)
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(messages.WORK_ORDER_COLUMNS)
    for number, alert in enumerate(sorted(alerts, key=lambda a: (a["severity"] != "alarm", a["opened_at"])), 1):
        asset = names.get(str(alert["asset_id"]), {})
        rul = alert.get("rul_p10_hours")
        default = DUE_HOURS.get(str(alert["severity"]), 168.0)
        due_hours = min(default, 0.5 * rul) if rul else default
        writer.writerow(
            [
                f"WO-{number:04d}",
                alert["alert_id"],
                alert["asset_id"],
                asset.get("name", ""),
                asset.get("area", ""),
                messages.PRIORITY.get(str(alert["severity"]), ""),
                messages.TRADE.get(str(alert["route"]), ""),
                _description(alert),
                _wib(alert["opened_at"]),
                _wib(alert["opened_at"] + due_hours * 3_600_000),
                f"{rul:.0f}" if rul else "",
                alert["workflow"],
            ]
        )
    return buffer.getvalue()
