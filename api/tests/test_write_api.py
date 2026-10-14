from __future__ import annotations

from datetime import UTC, datetime


def _first(client, kind: str) -> dict:
    items = client.get("/api/alerts", params={"status": "all", "kind": kind}).json()["items"]
    assert items
    assert all(item["kind"] == kind for item in items)
    return items[0]


def test_alert_filters_and_detail(client):
    alert = _first(client, "sensor")
    detail = client.get(f"/api/alerts/{alert['alert_id']}").json()
    assert detail["events"][0]["event"] == "opened"
    assert detail["route"] == "instrumentation"
    assert client.get("/api/alerts", params={"status": "bogus"}).status_code == 422
    assert client.get("/api/alerts/MA-000000-0000-X1").status_code == 404


def test_technician_actions_follow_the_lifecycle(client):
    machine = client.get("/api/alerts", params={"kind": "machine"}).json()["items"][0]
    path = f"/api/alerts/{machine['alert_id']}"
    if machine["workflow"] == "new":
        acknowledged = client.post(f"{path}/acknowledge", json={"by": "Dimas R."}).json()
        assert acknowledged["workflow"] == "acknowledged"
    again = client.post(f"{path}/acknowledge", json={"by": "Dimas R."})
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "invalid_alert_transition"
    bad = client.post(f"{path}/resolve", json={"by": "Dimas R.", "verdict": "maybe"})
    assert bad.status_code == 422
    resolved = client.post(
        f"{path}/resolve", json={"by": "Dimas R.", "verdict": "confirmed_fault", "finding": "Outer race spall"}
    ).json()
    assert (resolved["workflow"], resolved["verdict"]) == ("resolved", "confirmed_fault")
    assert resolved["events"][-1]["event"] == "resolved"
    precision = client.get("/api/feedback/precision").json()
    assert precision["resolved"] >= 1
    assert precision["weeks"]


def test_a_sensor_alert_cannot_be_confirmed_as_a_machine_fault(client):
    sensor = next(item for item in client.get("/api/alerts", params={"kind": "sensor"}).json()["items"])
    response = client.post(
        f"/api/alerts/{sensor['alert_id']}/resolve", json={"by": "Yoga T.", "verdict": "confirmed_fault"}
    )
    assert response.status_code == 409


def test_batch_ingestion_stores_readings_and_processes_completed_windows(client):
    as_of = client.get("/health").json()["as_of"] / 1000.0
    readings = []
    for minute in range(75):
        stamp = datetime.fromtimestamp(as_of + minute * 60 + 2, tz=UTC).isoformat()
        for signal, value in (
            ("vibration_rms", 2.2),
            ("bearing_temp", 55.0),
            ("motor_current", 240.0),
            ("discharge_pressure", 7.1),
            ("flow", 2000.0),
        ):
            readings.append({"asset_id": "K-310", "signal": signal, "ts": stamp, "value": value})
        readings.append({"asset_id": "SITE", "signal": "ambient_temp", "ts": stamp, "value": 29.0})
    readings.append({"asset_id": "ZZ-9", "signal": "flow", "ts": readings[0]["ts"], "value": 1.0})
    body = client.post("/api/ingest/batch", json={"readings": readings}).json()
    assert body["accepted"] == 75 * 6
    assert body["unknown_assets"] == 1
    assert body["windows_processed"] == {"K-310": 2}
    invalid = client.post(
        "/api/ingest/batch",
        json={"readings": [{"asset_id": "K-310", "signal": "flow", "ts": "2026-10-12T10:00:00", "value": 1}]},
    )
    assert invalid.status_code == 422
    assert invalid.json()["error"]["details"][0]["loc"][-1] == "ts"


def test_retraining_learns_a_new_model_version(client):
    outcome = client.post("/api/assets/F-401B/retrain").json()
    assert outcome["version"] == outcome["previous_version"] + 1
    assert outcome["windows"] > 100
    assert client.get("/api/assets/F-401B").json()["model"]["version"] == outcome["version"]
