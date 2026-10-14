"""A small synthetic plant built once for the API tests: a wearing bearing, a stuck sensor, a drifting one."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from asset_health.config import PipelineConfig
from asset_health.demo.build import build_demo
from asset_health.service.paths import DataPaths
from fastapi.testclient import TestClient
from health_api.main import create_app
from plant_sim.catalogue import Signal
from plant_sim.machine_faults import MachineFaultSpec
from plant_sim.sensor_faults import SensorFaultSpec
from plant_sim.truth import MachineFault, SensorFault
from sim_helpers import small_scenario


@pytest.fixture(scope="session")
def built(tmp_path_factory: pytest.TempPathFactory) -> DataPaths:
    paths = DataPaths(tmp_path_factory.mktemp("plant"))
    scenario = small_scenario(
        asset_ids=("F-401A", "F-401B", "K-310"),
        days=16.0,
        machine=[
            MachineFaultSpec(
                asset_id="F-401A", fault=MachineFault.BEARING_WEAR, start_day=10.0, life_hours=150.0, curvature=3.0
            )
        ],
        sensor=[
            SensorFaultSpec(asset_id="F-401B", signal=Signal.BEARING_TEMP, fault=SensorFault.STUCK, start_day=11.0),
            SensorFaultSpec(
                asset_id="K-310",
                signal=Signal.DISCHARGE_PRESSURE,
                fault=SensorFault.DRIFT,
                start_day=10.5,
                drift_per_day=0.08,
            ),
        ],
    ).model_copy(update={"training_days": 8.0})
    report = paths.root / "report.json"
    report.write_text(json.dumps({"label": "synthetic", "detection": {"recall": 1.0}}), encoding="utf-8")
    build_demo(paths, PipelineConfig(), scenario, stream_hours=6.0, report_path=report)
    return paths


@pytest.fixture
def client(built: DataPaths, tmp_path: Path) -> Iterator[TestClient]:
    with TestClient(create_app(built, dist=tmp_path / "no-web")) as test_client:
        yield test_client


@pytest.fixture
def empty_client(tmp_path: Path) -> Iterator[TestClient]:
    with TestClient(create_app(DataPaths(tmp_path / "nothing"), dist=tmp_path / "no-web")) as test_client:
        yield test_client
