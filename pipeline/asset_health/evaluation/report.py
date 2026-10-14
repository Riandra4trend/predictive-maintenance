"""The synthetic evaluation report: one JSON document with its conditions, and a Markdown rendering of it."""

from __future__ import annotations

import json
import math
from datetime import UTC, datetime
from pathlib import Path
from statistics import median
from typing import Any

from ..config import PipelineConfig
from ..version import app_version
from .events import DetectionMetrics
from .rul_metrics import ALPHA, RulMetrics
from .runner import DetectionRun


def _number(value: float | None, digits: int = 3) -> float | None:
    if value is None or not math.isfinite(value):
        return None
    return round(value, digits)


def _detection(run: DetectionRun) -> dict[str, Any]:
    metrics: DetectionMetrics = run.metrics
    return {
        "plants": run.plants,
        "assets": run.assets,
        "unmonitored_assets": run.unmonitored,
        "asset_days": _number(metrics.asset_days, 1),
        "machine_faults": metrics.machine_faults,
        "detected": metrics.detected,
        "recall": _number(metrics.recall),
        "machine_alerts": metrics.machine_alerts,
        "true_alerts": metrics.true_alerts,
        "false_alerts": metrics.false_alerts,
        "precision": _number(metrics.precision),
        "false_alerts_per_asset_day": _number(metrics.false_alerts_per_asset_day, 4),
        "sensor_induced_false_alerts": metrics.sensor_induced_false_alerts,
        "median_delay_hours": _number(median(metrics.delay_hours), 1) if metrics.delay_hours else None,
        "median_lead_hours_before_limit": _number(median(metrics.lead_hours), 1) if metrics.lead_hours else None,
        "bearing_faults_with_lead_time": len(metrics.lead_hours),
        "sensor_faults": metrics.sensor_faults,
        "sensor_rejected": metrics.sensor_rejected,
        "sensor_rejection_rate": _number(metrics.sensor_rejection_rate),
        "sensor_identified": metrics.sensor_identified,
        "sensor_identification_rate": _number(metrics.sensor_identification_rate),
        "sensor_type_correct": metrics.sensor_type_correct,
        "sensor_alerts": metrics.sensor_alerts,
        "false_sensor_alerts": metrics.false_sensor_alerts,
        "calibration_replay_alerts_per_day": _number(run.realized_calibration, 4),
        "by_fault": [
            {
                "fault": item.fault,
                "injected": item.injected,
                "detected": item.detected,
                "median_delay_hours": _number(item.median_delay_hours, 1),
            }
            for item in metrics.by_fault
        ],
    }


def _rul(metrics: RulMetrics) -> dict[str, Any]:
    return {
        "trajectories": metrics.trajectories,
        "with_estimate": metrics.with_estimate,
        "estimates": metrics.estimates,
        "rmse_hours": _number(metrics.rmse_hours, 1),
        "mae_hours": _number(metrics.mae_hours, 1),
        "p10_p90_coverage": _number(metrics.coverage),
        "mean_prognostic_horizon_hours": _number(metrics.mean_horizon_hours, 1),
        "mean_prognostic_horizon_share_of_life": _number(metrics.mean_horizon_share),
        "rmse_by_life_used": [
            {"from": low, "to": high, "rmse_hours": _number(rmse, 1), "estimates": count}
            for low, high, rmse, count in metrics.rmse_by_life_used
        ],
    }


def build_report(
    detection: DetectionRun, rul: RulMetrics, seeds: list[int], rul_seed: int, config: PipelineConfig
) -> dict[str, Any]:
    return {
        "label": "synthetic",
        "version": app_version(),
        "generated_at": datetime.now(tz=UTC).isoformat(timespec="seconds"),
        "conditions": {
            "data": "synthetic plant from plant_sim, 24 assets per plant, 49 days, the first 21 healthy for training",
            "plant_seeds": seeds,
            "run_to_failure_seed": rul_seed,
            "sample_seconds": config.sample_seconds,
            "window_minutes": config.window_seconds // 60,
            "target_false_alerts_per_asset_day": config.false_alerts_per_asset_day,
            "open_after_windows": config.open_after,
            "prognostic_horizon_alpha": ALPHA,
        },
        "detection": _detection(detection),
        "remaining_life": _rul(rul),
    }


def _cell(value: Any, suffix: str = "") -> str:
    return "not available" if value is None else f"{value}{suffix}"


def _share(value: Any) -> str:
    return "not available" if value is None else f"{value * 100:.1f}%"


def _detection_lines(detection: dict[str, Any]) -> list[str]:
    return [
        "## Detection",
        "",
        "| Measure | Value |",
        "| --- | --- |",
        f"| Plants, assets, monitored asset-days | {detection['plants']}, {detection['assets']}, "
        f"{detection['asset_days']} |",
        f"| Machine faults detected (recall) | {detection['detected']} of {detection['machine_faults']} "
        f"({_share(detection['recall'])}) |",
        f"| Machine alerts that matched a fault (precision) | {detection['true_alerts']} of "
        f"{detection['machine_alerts']} ({_share(detection['precision'])}) |",
        f"| False machine alerts per asset-day | {_cell(detection['false_alerts_per_asset_day'])} |",
        f"| Median delay after fault onset | {_cell(detection['median_delay_hours'], ' h')} |",
        "| Median lead time before the bearing vibration limit | "
        f"{_cell(detection['median_lead_hours_before_limit'], ' h')} "
        f"({detection['bearing_faults_with_lead_time']} bearing faults) |",
        f"| Sensor faults with no machine alert (rejection) | {detection['sensor_rejected']} of "
        f"{detection['sensor_faults']} ({_share(detection['sensor_rejection_rate'])}) |",
        f"| Sensor faults identified on the right signal | {detection['sensor_identified']} of "
        f"{detection['sensor_faults']} ({_share(detection['sensor_identification_rate'])}) |",
        f"| Sensor alerts matching no injected sensor fault | {detection['false_sensor_alerts']} of "
        f"{detection['sensor_alerts']} |",
        "",
        "| Fault | Injected | Detected | Median delay after onset |",
        "| --- | --- | --- | --- |",
        *[
            f"| {item['fault']} | {item['injected']} | {item['detected']} | {_cell(item['median_delay_hours'], ' h')} |"
            for item in detection["by_fault"]
        ],
    ]


def _life_lines(life: dict[str, Any], alpha: Any) -> list[str]:
    return [
        "## Remaining useful life",
        "",
        "| Measure | Value |",
        "| --- | --- |",
        f"| Run-to-failure units with an estimate | {life['with_estimate']} of {life['trajectories']} |",
        f"| Estimates scored | {life['estimates']} |",
        f"| RMSE, MAE | {_cell(life['rmse_hours'], ' h')}, {_cell(life['mae_hours'], ' h')} |",
        f"| True remaining life inside the P10 to P90 range | {_share(life['p10_p90_coverage'])} |",
        f"| Mean prognostic horizon (alpha {alpha}) | {_cell(life['mean_prognostic_horizon_hours'], ' h')}, "
        f"{_share(life['mean_prognostic_horizon_share_of_life'])} of the life |",
        *[
            f"| RMSE with {round(item['from'] * 100)} to {round(item['to'] * 100)}% of life used | "
            f"{_cell(item['rmse_hours'], ' h')} ({item['estimates']} estimates) |"
            for item in life["rmse_by_life_used"]
        ],
    ]


def render_markdown(report: dict[str, Any]) -> str:
    """The same report as a readable page; every figure is copied from the JSON, nothing is recomputed."""
    conditions = report["conditions"]
    seeds = ", ".join(str(seed) for seed in conditions["plant_seeds"])
    lines = [
        "# Synthetic evaluation",
        "",
        f"Generated by `asset-health evaluate` (version {report['version']}, {report['generated_at']}). "
        "Every number here comes from simulated plants with injected faults, not from a real site.",
        "",
        f"Conditions: {conditions['data']}; plant seeds {seeds}; {conditions['sample_seconds']} s samples in "
        f"{conditions['window_minutes']} minute windows; alert limits set for "
        f"{conditions['target_false_alerts_per_asset_day']} false alerts per asset-day; an alert opens after "
        f"{conditions['open_after_windows']} windows over the limit; run-to-failure seed "
        f"{conditions['run_to_failure_seed']}.",
        "",
        *_detection_lines(report["detection"]),
        "",
        *_life_lines(report["remaining_life"], conditions["prognostic_horizon_alpha"]),
        "",
    ]
    return "\n".join(lines)


def write_report(report: dict[str, Any], path: Path) -> None:
    """Write the JSON report and its Markdown rendering beside it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    path.with_suffix(".md").write_text(render_markdown(report), encoding="utf-8", newline="\n")
