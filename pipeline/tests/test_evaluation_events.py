from __future__ import annotations

import json
import math

import pytest
from asset_health.config import PipelineConfig
from asset_health.demo.plant_adapter import TruthEpisode
from asset_health.evaluation.events import AlertRecord, detection_metrics
from asset_health.evaluation.report import build_report, render_markdown, write_report
from asset_health.evaluation.rul_metrics import RulMetrics
from asset_health.evaluation.runner import DetectionRun

H = 3600.0


def _episode(
    asset: str,
    category: str,
    fault: str,
    start: float,
    end: float,
    signal: str | None = None,
    failure: float | None = None,
) -> TruthEpisode:
    return TruthEpisode(asset, category, fault, signal, start * H, end * H, failure and failure * H, None)


def test_events_are_matched_to_alerts_on_the_same_asset_and_time():
    episodes = [
        _episode("P-1", "machine", "bearing_wear", 10, 100, failure=100),
        _episode("P-2", "machine", "cavitation", 20, 60),
        _episode("P-3", "sensor", "stuck", 30, 50, signal="bearing_temp"),
        _episode("P-4", "sensor", "drift", 30, 80, signal="flow"),
    ]
    alerts = [
        AlertRecord("P-1", "machine", 40 * H),
        AlertRecord("P-1", "machine", 120 * H),
        AlertRecord("P-2", "machine", 5 * H),
        AlertRecord("P-3", "sensor", 31 * H, "bearing_temp", "stuck"),
        AlertRecord("P-4", "sensor", 40 * H, "flow", "spikes"),
        AlertRecord("P-4", "machine", 70 * H),
        AlertRecord("P-5", "sensor", 10 * H, "vibration_rms", "flatline"),
    ]
    metrics = detection_metrics(alerts, episodes, asset_days=100.0)
    assert (metrics.machine_faults, metrics.detected) == (2, 1)
    assert (metrics.true_alerts, metrics.false_alerts) == (1, 3)
    assert metrics.precision == pytest.approx(0.25)
    assert metrics.false_alerts_per_asset_day == pytest.approx(0.03)
    assert metrics.sensor_induced_false_alerts == 1
    assert metrics.lead_hours == [60.0]
    assert metrics.delay_hours == [30.0]
    assert (metrics.sensor_faults, metrics.sensor_rejected) == (2, 1)
    assert (metrics.sensor_identified, metrics.sensor_type_correct) == (2, 1)
    assert metrics.false_sensor_alerts == 1
    by_fault = {item.fault: item for item in metrics.by_fault}
    assert by_fault["cavitation"].detected == 0
    assert by_fault["bearing_wear"].median_delay_hours == 30.0


def test_the_report_carries_its_conditions_and_the_markdown_copies_its_figures(tmp_path):
    episodes = [_episode("P-1", "machine", "bearing_wear", 10, 100, failure=100)]
    metrics = detection_metrics([AlertRecord("P-1", "machine", 40 * H)], episodes, asset_days=28.0)
    detection = DetectionRun(metrics=metrics, plants=1, assets=1, unmonitored=0, realized_calibration=0.01)
    rul = RulMetrics(
        trajectories=2,
        with_estimate=1,
        estimates=10,
        rmse_hours=12.345,
        mae_hours=math.nan,
        coverage=0.5,
        mean_horizon_hours=40.0,
        mean_horizon_share=0.25,
        rmse_by_life_used=[(0.0, 0.5, 20.0, 4), (0.5, 1.0, 5.0, 6)],
    )
    report = build_report(detection, rul, [11], 7, PipelineConfig())
    assert report["label"] == "synthetic"
    assert report["conditions"]["plant_seeds"] == [11]
    assert report["remaining_life"]["rmse_hours"] == 12.3
    assert report["remaining_life"]["mae_hours"] is None
    page = render_markdown(report)
    assert "| Machine faults detected (recall) | 1 of 1 (100.0%) |" in page
    assert "| RMSE, MAE | 12.3 h, not available |" in page
    assert "| RMSE with 50 to 100% of life used | 5.0 h (6 estimates) |" in page
    write_report(report, tmp_path / "evaluation.json")
    assert json.loads((tmp_path / "evaluation.json").read_text(encoding="utf-8")) == report
    assert (tmp_path / "evaluation.md").read_text(encoding="utf-8") == page
