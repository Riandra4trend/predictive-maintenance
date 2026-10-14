"""Every user-facing sentence the API sends: error messages by code, and the work-order export's copy."""

from __future__ import annotations

BAD_REQUEST = "bad_request"
NOT_FOUND = "not_found"
VALIDATION_ERROR = "validation_error"
INTERNAL_ERROR = "internal_error"
UNKNOWN_ASSET = "unknown_asset"
ALERT_NOT_FOUND = "alert_not_found"
INVALID_ALERT_TRANSITION = "invalid_alert_transition"
WAREHOUSE_NOT_READY = "warehouse_not_ready"
MODEL_NOT_FOUND = "model_not_found"
REPORT_NOT_AVAILABLE = "report_not_available"
INSUFFICIENT_HISTORY = "insufficient_history"

ERROR_MESSAGES: dict[str, str] = {
    BAD_REQUEST: "The request could not be processed.",
    NOT_FOUND: "Nothing was found at this address.",
    VALIDATION_ERROR: "Some fields are missing or invalid.",
    INTERNAL_ERROR: "Something went wrong on our side. Quote the request reference if you report it.",
    UNKNOWN_ASSET: "This asset is not in the register.",
    ALERT_NOT_FOUND: "This alert does not exist.",
    INVALID_ALERT_TRANSITION: "This alert cannot take that action in its current state.",
    WAREHOUSE_NOT_READY: "No plant data yet. Build the synthetic plant with npm run demo, then reload.",
    MODEL_NOT_FOUND: "This asset has no trained model yet.",
    REPORT_NOT_AVAILABLE: "No evaluation report yet. Run npm run evaluate, then rebuild with npm run demo.",
    INSUFFICIENT_HISTORY: "Not enough healthy history to learn a baseline for this asset.",
}


def error_message(code: str) -> str:
    return ERROR_MESSAGES.get(code, ERROR_MESSAGES[INTERNAL_ERROR])


WORK_ORDER_COLUMNS = (
    "work_order",
    "alert_id",
    "asset_id",
    "asset_name",
    "area",
    "priority",
    "trade",
    "description",
    "opened_wib",
    "due_wib",
    "remaining_life_p10_running_hours",
    "status",
)
PRIORITY = {"alarm": "P1 urgent", "warning": "P2 planned", "advisory": "P3 instrument check"}
TRADE = {"reliability": "Mechanical", "instrumentation": "Instrumentation"}
FAULT_DESCRIPTION = {
    "machine": "Investigate abnormal behaviour; leading signals: {signals}",
    "stuck": "Check {signal} transmitter: reading frozen",
    "flatline": "Check {signal} loop and cabling: reading pinned to range limit",
    "drift": "Calibrate {signal} transmitter: reading drifting from expected value",
    "spikes": "Check {signal} wiring and terminals: intermittent spikes",
}
SIGNAL_LABEL = {
    "vibration_rms": "vibration",
    "bearing_temp": "bearing temperature",
    "motor_current": "motor current",
    "discharge_pressure": "discharge pressure",
    "flow": "flow",
}
WORK_ORDER_FILENAME = "asset-health-work-orders.csv"
