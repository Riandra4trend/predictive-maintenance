"""Write what a processor produced (windows, alerts, remaining life) into the warehouse."""

from __future__ import annotations

from ..processing.processor import AssetProcessor, WindowResults
from ..storage.alerts_repo import save_alerts
from ..storage.assets_repo import save_rul
from ..storage.warehouse import Warehouse
from ..storage.windows_repo import save_windows


def persist(warehouse: Warehouse, processor: AssetProcessor, results: list[WindowResults]) -> None:
    for chunk in results:
        save_windows(warehouse, chunk)
    save_alerts(warehouse, processor.alerts)
    estimate = processor.rul_estimate
    if estimate is not None:
        save_rul(warehouse, processor.profile.asset_id, estimate, processor.rul.estimates)
