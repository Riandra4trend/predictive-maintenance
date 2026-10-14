from __future__ import annotations

import math

import numpy as np
from asset_health.alerts.lifecycle import Alert, AlertKind, Route, Severity, Verdict, resolve
from asset_health.contracts import Signal
from asset_health.storage.alerts_repo import get_alert, list_alerts, save_alerts
from asset_health.storage.assets_repo import jsonable
from asset_health.storage.lake import ReadingBatch, ReadingLake
from asset_health.storage.warehouse import Warehouse
from pipe_helpers import ORIGIN

DAY = 86400.0


def _batch(asset: str, signal: str, ts: np.ndarray, value: float) -> ReadingBatch:
    n = ts.size
    return ReadingBatch(
        np.full(n, asset, dtype=object),
        np.full(n, signal, dtype=object),
        ts,
        np.full(n, value),
        np.zeros(n, dtype=np.int8),
    )


def test_readings_land_in_day_partitions_and_read_back_in_time_order(tmp_path):
    lake = ReadingLake(tmp_path / "lake")
    ts = ORIGIN + DAY - 1800 + np.arange(60) * 60.0
    days = lake.append(_batch("P-900", "flow", ts[::-1].copy(), 50.0))
    assert len(days) == 2
    assert lake.days() == days
    assert {path.parent.name for path in (tmp_path / "lake").rglob("*.parquet")} == {f"day={day}" for day in days}
    samples = lake.read_asset("P-900", ORIGIN, ORIGIN + 2 * DAY)[Signal.FLOW]
    np.testing.assert_allclose(samples.ts, ts)
    assert lake.read_asset("P-900", ORIGIN + DAY, ORIGIN + 2 * DAY)[Signal.FLOW].ts.size == 30


def test_a_resent_reading_is_read_once_with_the_latest_value(tmp_path):
    lake = ReadingLake(tmp_path / "lake")
    ts = ORIGIN + np.arange(10) * 60.0
    lake.append(_batch("P-900", "flow", ts, 50.0))
    lake.append(_batch("P-900", "flow", ts[:3].copy(), 51.0))
    samples = lake.read_asset("P-900", ORIGIN, ORIGIN + 3600)[Signal.FLOW]
    assert samples.ts.size == 10
    np.testing.assert_allclose(samples.value[:3], 51.0)
    buckets = lake.bucketed("P-900", "flow", ORIGIN, ORIGIN + 3600, 300)
    assert buckets["mean"][0] == (3 * 51.0 + 2 * 50.0) / 5
    assert buckets["mean"][1] == 50.0


def test_an_empty_lake_reads_as_empty(tmp_path):
    lake = ReadingLake(tmp_path / "lake")
    assert lake.read_asset("P-900", ORIGIN, ORIGIN + DAY)[Signal.FLOW].ts.size == 0
    assert lake.read_ambient(ORIGIN, ORIGIN + DAY).ts.size == 0


def test_alerts_upsert_with_their_events(tmp_path):
    warehouse = Warehouse(tmp_path / "w.duckdb")
    alert = Alert(
        "MA-1",
        "P-900",
        AlertKind.MACHINE,
        Route.RELIABILITY,
        Severity.WARNING,
        ORIGIN,
        ORIGIN,
        1,
        contributions={"vibration_rms": 3.0, "flow": 1.0},
    )
    save_alerts(warehouse, [alert])
    resolve(alert, Verdict.CONFIRMED_FAULT, "Rudi H.", ORIGIN + 7200, "Bearing replaced")
    save_alerts(warehouse, [alert])
    rows = list_alerts(warehouse)
    assert len(rows) == 1
    stored = get_alert(warehouse, "MA-1")
    assert stored is not None
    assert stored["verdict"] == "confirmed_fault"
    assert stored["contributions"] == {"vibration_rms": 0.75, "flow": 0.25}
    assert [event["event"] for event in stored["events"]] == ["resolved"]
    assert stored["resolved_at"] == (ORIGIN + 7200) * 1000
    warehouse.close()


def test_json_payloads_never_carry_nan():
    cleaned = jsonable({"a": math.nan, "b": [1.0, math.inf, (2.0, math.nan)], "c": "x"})
    assert cleaned == {"a": None, "b": [1.0, None, [2.0, None]], "c": "x"}
