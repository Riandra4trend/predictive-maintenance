"""Technician verdicts as a learning signal: precision over time, and which windows may enter a new baseline.

Precision counts resolved machine alerts: a confirmed fault is a hit; a false alarm or a fault that turned out to
be the sensor's is a miss for the machine channel. It is tracked per week the alert opened (WIB) and per model
version, so a retrained model is judged on its own alerts.

When an asset is retrained, windows inside an unresolved alert, a confirmed fault or a sensor fault never enter
the baseline, so the model cannot learn a fault as normal. Windows inside a false alarm join it only after a
follow-up period with no confirmed fault on that asset, because a vibration trend can show a defect before a
walk-down can; then they teach the model that this behaviour is normal.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

import numpy as np

from ..arrays import BoolArray
from .lifecycle import Verdict

WIB = timedelta(hours=7)
WEEK_MS = 7 * 86_400_000
FOLLOW_UP_DAYS = 7.0
MARGIN_WINDOWS = 2
HIT = str(Verdict.CONFIRMED_FAULT)
MISSES = {str(Verdict.FALSE_ALARM), str(Verdict.SENSOR_FAULT)}


def week_start_ms(epoch_ms: float) -> int:
    local = datetime.fromtimestamp(epoch_ms / 1000.0, tz=UTC) + WIB
    monday = (local - timedelta(days=local.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    return int((monday - WIB).timestamp() * 1000)


def _tally(alerts: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    verdicts = [str(alert.get("verdict") or "") for alert in alerts]
    hits = sum(verdict == HIT for verdict in verdicts)
    misses = sum(verdict in MISSES for verdict in verdicts)
    return {
        "confirmed": hits,
        "false_alarm": sum(verdict == str(Verdict.FALSE_ALARM) for verdict in verdicts),
        "sensor_fault": sum(verdict == str(Verdict.SENSOR_FAULT) for verdict in verdicts),
        "unresolved": sum(verdict == "" for verdict in verdicts),
        "precision": hits / (hits + misses) if hits + misses else None,
    }


def precision_by_week(machine_alerts: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    weeks: dict[int, list[Mapping[str, Any]]] = {}
    for alert in machine_alerts:
        weeks.setdefault(week_start_ms(float(alert["opened_at"])), []).append(alert)
    out: list[dict[str, Any]] = []
    running: list[Mapping[str, Any]] = []
    for week in sorted(weeks):
        running += weeks[week]
        cumulative = _tally(running)["precision"]
        out.append({"week_start": week, **_tally(weeks[week]), "cumulative_precision": cumulative})
    return out


def precision_by_model(machine_alerts: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    versions: dict[int, list[Mapping[str, Any]]] = {}
    for alert in machine_alerts:
        versions.setdefault(int(alert["model_version"]), []).append(alert)
    return [{"model_version": version, **_tally(items)} for version, items in sorted(versions.items())]


def _confirmed_soon_after(alerts: Sequence[Mapping[str, Any]], asset_id: str, after_ms: float) -> bool:
    horizon = after_ms + FOLLOW_UP_DAYS * 86_400_000
    return any(
        a["asset_id"] == asset_id and a.get("verdict") == HIT and after_ms <= float(a["opened_at"]) <= horizon
        for a in alerts
    )


def baseline_mask(
    starts_ms: np.ndarray, asset_id: str, alerts: Sequence[Mapping[str, Any]], now_ms: float, window_ms: float
) -> BoolArray:
    keep = np.ones(starts_ms.shape[0], dtype=np.bool_)
    for alert in (a for a in alerts if a["asset_id"] == asset_id):
        end = alert.get("cleared_at") or alert.get("resolved_at") or now_ms
        span = (starts_ms >= float(alert["opened_at"]) - MARGIN_WINDOWS * window_ms) & (starts_ms <= float(end))
        verdict = alert.get("verdict")
        resolved = alert.get("resolved_at")
        learnable = (
            verdict == str(Verdict.FALSE_ALARM)
            and resolved is not None
            and float(resolved) + FOLLOW_UP_DAYS * 86_400_000 <= now_ms
            and not _confirmed_soon_after(alerts, asset_id, float(resolved))
        )
        if not learnable:
            keep &= ~span
    return keep
