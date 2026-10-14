from __future__ import annotations

import csv
import io
import json

from asset_health.version import REPOSITORY_ROOT

VERSION = json.loads((REPOSITORY_ROOT / "package.json").read_text(encoding="utf-8"))["version"]


def _error(response, status: int, code: str) -> dict:
    assert response.status_code == status
    error = response.json()["error"]
    assert error["code"] == code
    assert error["message"]
    assert error["request_id"] == response.headers["X-Request-ID"]
    return error


def test_health_names_the_build_and_the_data_state(client, empty_client):
    body = client.get("/health").json()
    assert (body["status"], body["version"], body["warehouse"]) == ("ok", VERSION, "ready")
    assert body["as_of"] > 0
    assert empty_client.get("/health").json()["warehouse"] == "missing"
    _error(empty_client.get("/api/plant"), 503, "warehouse_not_ready")


def test_the_overview_shows_each_asset_in_its_state(client):
    overview = client.get("/api/plant").json()
    tiles = {tile["asset_id"]: tile for area in overview["areas"] for tile in area["assets"]}
    assert set(tiles) == {"F-401A", "F-401B", "K-310"}
    assert tiles["F-401A"]["state"] in ("warning", "alarm")
    assert tiles["F-401A"]["open_alert"]["kind"] == "machine"
    assert tiles["F-401B"]["state"] == "advisory"
    assert tiles["K-310"]["state"] == "advisory"
    assert len(tiles["F-401A"]["trend"]) == 144
    assert overview["kpis"]["assets"] == 3
    assert overview["site"]["synthetic"] is True


def test_asset_detail_series_and_remaining_life(client):
    detail = client.get("/api/assets/F-401A").json()
    assert detail["asset"]["units"]["vibration_rms"] == "mm/s"
    assert detail["latest"]["signals"][0]["signal"] == "vibration_rms"
    assert detail["model"]["bands"]
    windows = client.get("/api/assets/F-401A/windows", params={"hours": 72}).json()
    assert len(windows["start"]) == 144
    assert set(windows["contributions"]) == {
        "vibration_rms",
        "bearing_temp",
        "motor_current",
        "discharge_pressure",
        "flow",
    }
    signals = client.get("/api/assets/F-401A/signals", params={"hours": 24}).json()
    assert 0 < len(signals["signals"]["flow"]["t"]) <= 600
    assert signals["ambient"]["mean"]
    rul = client.get("/api/assets/F-401A/rul").json()
    assert rul["status"] in ("ok", "poor_fit", "beyond_horizon", "insufficient_data", "no_trend", "healthy")
    assert rul["limit"] == 7.1


def test_unknown_or_malformed_assets_get_the_error_envelope(client):
    _error(client.get("/api/assets/X-404"), 404, "unknown_asset")
    error = _error(client.get("/api/assets/not an asset"), 422, "validation_error")
    assert error["details"][0]["loc"][-1] == "asset_id"
    _error(client.get("/api/nothing-here"), 404, "not_found")


def test_sensor_matrix_report_and_work_orders(client):
    matrix = client.get("/api/sensors").json()
    stuck = next(row for row in matrix["assets"] if row["asset_id"] == "F-401B")
    assert next(cell for cell in stuck["cells"] if cell["signal"] == "bearing_temp")["status"] == "stuck"
    assert client.get("/api/report").json()["label"] == "synthetic"
    response = client.get("/api/work-orders.csv")
    assert response.headers["content-type"].startswith("text/csv")
    rows = list(csv.DictReader(io.StringIO(response.text)))
    assert rows
    assert {row["trade"] for row in rows} <= {"Mechanical", "Instrumentation"}
    assert any("transmitter" in row["description"] for row in rows)


def test_a_request_id_is_echoed_when_valid(client):
    response = client.get("/health", headers={"X-Request-ID": "trace-12345678"})
    assert response.headers["X-Request-ID"] == "trace-12345678"
