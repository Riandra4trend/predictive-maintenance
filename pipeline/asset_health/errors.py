"""Typed domain errors. Each carries a stable ``code`` that the API maps once to an HTTP response."""

from __future__ import annotations

from typing import Any


class AssetHealthError(Exception):
    code = "asset_health_error"

    def __init__(self, message: str, details: Any = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details


class UnknownAssetError(AssetHealthError):
    code = "unknown_asset"


class AlertNotFoundError(AssetHealthError):
    code = "alert_not_found"


class AlertTransitionError(AssetHealthError):
    """A technician action that the alert's current workflow state does not allow."""

    code = "invalid_alert_transition"


class InsufficientHistoryError(AssetHealthError):
    """Not enough healthy steady-state windows to learn a baseline."""

    code = "insufficient_history"


class WarehouseNotReadyError(AssetHealthError):
    code = "warehouse_not_ready"


class ModelNotFoundError(AssetHealthError):
    code = "model_not_found"


class TelemetryRejectedError(AssetHealthError):
    code = "telemetry_rejected"
