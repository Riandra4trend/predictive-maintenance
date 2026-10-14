"""Plant facts, the asset register with each asset's model card, remaining-life estimates and reports."""

from __future__ import annotations

import json
import math
from dataclasses import asdict
from datetime import UTC, datetime
from typing import Any

import numpy as np

from ..contracts import AssetProfile
from ..detection.model import AssetModel
from ..detection.regimes import regime_name
from ..rul.tracker import RulEstimate
from .warehouse import Warehouse


def _time(epoch_seconds: float) -> datetime:
    return datetime.fromtimestamp(epoch_seconds, tz=UTC).replace(tzinfo=None)


def jsonable(value: Any) -> Any:
    """Replace NaN and infinity, which JSON cannot carry, with null, at any depth."""
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {key: jsonable(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [jsonable(item) for item in value]
    return value


def save_plant(warehouse: Warehouse, facts: dict[str, str]) -> None:
    with warehouse.session() as connection:
        connection.executemany("INSERT OR REPLACE INTO plant VALUES (?, ?)", list(facts.items()))


def plant_facts(warehouse: Warehouse) -> dict[str, str]:
    return {str(row["key"]): str(row["value"]) for row in warehouse.rows("SELECT key, value FROM plant")}


def model_card(model: AssetModel) -> dict[str, Any]:
    loads = model.regimes.centroid_load()
    bands = []
    for band, calibration in sorted(model.calibration.items()):
        bands.append(
            {
                "band": band,
                "name": regime_name(band),
                "current_share": float(loads[band, 0]),
                "flow_share": float(loads[band, 1]),
                "windows": calibration.windows,
                "forest_limit": calibration.forest.level,
                "pca_limit": calibration.pca.level,
                "tail_method": calibration.pca.method,
                "tail_shape": calibration.pca.shape,
                "tail_peaks": calibration.pca.peaks,
                "vibration_baseline": model.vib_baseline.get(band),
            }
        )
    first = next(iter(model.calibration.values()))
    return {
        "version": model.version,
        "trained_from": model.trained_from,
        "trained_to": model.trained_to,
        "training_windows": model.training_windows,
        "regime_silhouette": model.regimes.silhouette,
        "bands": bands,
        "target_alerts_per_day": first.target_alerts_per_day,
        "replayed_alerts_per_day": model.realized_alerts_per_day(),
        "hi_reference": model.hi_reference,
        "hi_sigma": model.hi_sigma,
        "rest_check": model.rest.available,
    }


def save_asset(warehouse: Warehouse, profile: AssetProfile, position: int, model: AssetModel) -> None:
    warehouse.execute(
        "INSERT OR REPLACE INTO assets VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        [
            profile.asset_id,
            profile.name,
            profile.area,
            profile.asset_type,
            position,
            profile.model_dump_json(),
            model.version,
            json.dumps(jsonable(model_card(model))),
        ],
    )


def assets(warehouse: Warehouse) -> list[dict[str, Any]]:
    rows = warehouse.rows("SELECT * FROM assets ORDER BY position")
    for row in rows:
        row["profile"] = json.loads(row["profile"])
        row["model"] = json.loads(row["model"])
    return rows


def profile_of(warehouse: Warehouse, asset_id: str) -> AssetProfile | None:
    rows = warehouse.rows("SELECT profile FROM assets WHERE asset_id = ?", [asset_id])
    return AssetProfile.model_validate_json(rows[0]["profile"]) if rows else None


def _optional(values: list[float | None]) -> np.ndarray:
    return np.array([np.nan if value is None else value for value in values], dtype=np.float64)


def _history_frame(asset_id: str, history: list[RulEstimate]) -> dict[str, np.ndarray]:
    return {
        "asset_id": np.full(len(history), asset_id),
        "as_of": np.array([round(item.as_of * 1000.0) for item in history], dtype="datetime64[ms]"),
        "status": np.array([str(item.status) for item in history]),
        "p10": _optional([item.p10 for item in history]),
        "p50": _optional([item.p50 for item in history]),
        "p90": _optional([item.p90 for item in history]),
        "hi_now": _optional([item.hi_now for item in history]),
    }


def save_rul(warehouse: Warehouse, asset_id: str, estimate: RulEstimate, history: list[RulEstimate]) -> None:
    """Store the latest estimate and replace the asset's estimate history in one bulk insert."""
    payload = jsonable(asdict(estimate))
    warehouse.execute(
        "INSERT OR REPLACE INTO rul VALUES (?, ?, ?, ?)",
        [asset_id, _time(estimate.as_of), estimate.status, json.dumps(payload)],
    )
    with warehouse.session() as connection:
        connection.execute("DELETE FROM rul_history WHERE asset_id = ?", [asset_id])
        if not history:
            return
        connection.register("history", _history_frame(asset_id, history))
        try:
            nullable = ", ".join(
                f"CASE WHEN isnan({name}) THEN NULL ELSE {name} END" for name in ("p10", "p50", "p90", "hi_now")
            )
            connection.execute(f"INSERT INTO rul_history SELECT asset_id, as_of, status, {nullable} FROM history")
        finally:
            connection.unregister("history")


def rul_of(warehouse: Warehouse, asset_id: str) -> dict[str, Any] | None:
    rows = warehouse.rows("SELECT payload FROM rul WHERE asset_id = ?", [asset_id])
    if not rows:
        return None
    payload: dict[str, Any] = json.loads(rows[0]["payload"])
    payload["trend"] = warehouse.rows(
        "SELECT epoch_ms(as_of) AS as_of, p10, p50, p90 FROM rul_history WHERE asset_id = ? AND status = 'ok' "
        "ORDER BY as_of",
        [asset_id],
    )
    return payload


def all_rul(warehouse: Warehouse) -> dict[str, dict[str, Any]]:
    return {
        str(row["asset_id"]): json.loads(row["payload"]) for row in warehouse.rows("SELECT asset_id, payload FROM rul")
    }


EVALUATION_REPORT = "evaluation"


def save_report(warehouse: Warehouse, name: str, payload: dict[str, Any]) -> None:
    warehouse.execute("INSERT OR REPLACE INTO reports VALUES (?, ?)", [name, json.dumps(jsonable(payload))])


def report(warehouse: Warehouse, name: str) -> dict[str, Any] | None:
    rows = warehouse.rows("SELECT payload FROM reports WHERE name = ?", [name])
    return json.loads(rows[0]["payload"]) if rows else None
