"""One asset: detail, window scores, raw signals, remaining life, and retraining from technician verdicts."""

from __future__ import annotations

from dataclasses import asdict
from typing import Annotated, Any

from asset_health.service.retrain import retrain_asset
from asset_health.storage.assets_repo import plant_facts
from fastapi import APIRouter, Depends, Path, Query

from ..schemas import ASSET_ID
from ..services import Services, services
from ..views.asset_view import asset_detail, rul_detail
from ..views.common import as_of_ms, asset_row
from ..views.series import signal_series, window_series

router = APIRouter(prefix="/api/assets", tags=["assets"])
AssetIdPath = Annotated[str, Path(pattern=ASSET_ID)]
Hours = Annotated[int, Query(ge=1, le=24 * 60)]


@router.get("/{asset_id}")
def detail(asset_id: AssetIdPath, held: Annotated[Services, Depends(services)]) -> dict[str, Any]:
    return asset_detail(held.warehouse(), asset_id)


@router.get("/{asset_id}/windows")
def windows(asset_id: AssetIdPath, held: Annotated[Services, Depends(services)], hours: Hours = 168) -> dict[str, Any]:
    return window_series(held.warehouse(), asset_id, hours)


@router.get("/{asset_id}/signals")
def signals(asset_id: AssetIdPath, held: Annotated[Services, Depends(services)], hours: Hours = 48) -> dict[str, Any]:
    return signal_series(held.warehouse(), held.lake(), asset_id, hours)


@router.get("/{asset_id}/rul")
def rul(asset_id: AssetIdPath, held: Annotated[Services, Depends(services)]) -> dict[str, Any]:
    return rul_detail(held.warehouse(), asset_id)


@router.post("/{asset_id}/retrain")
def retrain(asset_id: AssetIdPath, held: Annotated[Services, Depends(services)]) -> dict[str, Any]:
    warehouse = held.warehouse()
    row = asset_row(warehouse, asset_id)
    outcome = retrain_asset(
        held.paths, warehouse, asset_id, as_of_ms(plant_facts(warehouse)), int(row["position"]), held.config
    )
    return asdict(outcome)
