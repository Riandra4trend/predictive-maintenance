"""Technician actions on stored alerts.

An action is applied to the alert object inside the asset's runtime, so the alert engine sees the verdict on the
next window (a resolution while the condition is still active suppresses a duplicate), and the warehouse row is
rewritten from that same object. Actions run under the asset's lock, one at a time per asset.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from ..alerts.lifecycle import Alert, Verdict, acknowledge, resolve
from ..errors import AlertNotFoundError
from ..storage.alerts_repo import get_alert, save_alerts
from ..storage.warehouse import Warehouse
from .paths import DataPaths
from .runtime import asset_lock, load_runtime, save_runtime


def _apply(paths: DataPaths, warehouse: Warehouse, alert_id: str, action: Callable[[Alert], None]) -> dict[str, Any]:
    stored = get_alert(warehouse, alert_id)
    if stored is None:
        raise AlertNotFoundError("no such alert", {"alert_id": alert_id})
    asset_id = str(stored["asset_id"])
    with asset_lock(asset_id):
        processor = load_runtime(paths, asset_id)
        alert = next((item for item in processor.alerts if item.alert_id == alert_id), None)
        if alert is None:
            raise AlertNotFoundError("alert is not held by the asset runtime", {"alert_id": alert_id})
        action(alert)
        save_alerts(warehouse, [alert])
        save_runtime(paths, processor)
    refreshed = get_alert(warehouse, alert_id)
    assert refreshed is not None
    return refreshed


def acknowledge_alert(paths: DataPaths, warehouse: Warehouse, alert_id: str, by: str, at: float) -> dict[str, Any]:
    return _apply(paths, warehouse, alert_id, lambda alert: acknowledge(alert, by, at))


def resolve_alert(
    paths: DataPaths,
    warehouse: Warehouse,
    alert_id: str,
    verdict: Verdict,
    by: str,
    at: float,
    finding: str | None,
    note: str | None,
) -> dict[str, Any]:
    return _apply(paths, warehouse, alert_id, lambda alert: resolve(alert, verdict, by, at, finding, note))
