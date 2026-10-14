"""Plant-wide endpoints: overview, sensor health, precision, evaluation report, work-order export, ingestion."""

from __future__ import annotations

from typing import Annotated, Any

from asset_health.contracts import BatchIngestRequest
from asset_health.service.ingest_service import ingest_and_process
from asset_health.storage.assets_repo import EVALUATION_REPORT, report
from fastapi import APIRouter, Depends
from fastapi.responses import Response

from .. import messages
from ..errors import ReportNotAvailableError
from ..services import Services, services
from ..views.fleet import precision, sensor_matrix, work_orders_csv
from ..views.overview import plant_overview

router = APIRouter(prefix="/api", tags=["plant"])
CSV_TYPE = "text/csv; charset=utf-8"


@router.get("/plant")
def plant(held: Annotated[Services, Depends(services)]) -> dict[str, Any]:
    return plant_overview(held.warehouse())


@router.get("/sensors")
def sensors(held: Annotated[Services, Depends(services)]) -> dict[str, Any]:
    return sensor_matrix(held.warehouse())


@router.get("/feedback/precision")
def feedback_precision(held: Annotated[Services, Depends(services)]) -> dict[str, Any]:
    return precision(held.warehouse())


@router.get("/report")
def evaluation_report(held: Annotated[Services, Depends(services)]) -> dict[str, Any]:
    payload = report(held.warehouse(), EVALUATION_REPORT)
    if payload is None:
        raise ReportNotAvailableError()
    return payload


@router.get("/work-orders.csv")
def work_orders(held: Annotated[Services, Depends(services)]) -> Response:
    headers = {"Content-Disposition": f'attachment; filename="{messages.WORK_ORDER_FILENAME}"'}
    return Response(work_orders_csv(held.warehouse()), media_type=CSV_TYPE, headers=headers)


@router.post("/ingest/batch")
def ingest(body: BatchIngestRequest, held: Annotated[Services, Depends(services)]) -> dict[str, Any]:
    processed = ingest_and_process(held.paths, held.warehouse(), held.lake(), body.readings, held.config)
    outcome = processed.outcome
    return {
        "received": outcome.received,
        "accepted": outcome.accepted,
        "duplicates": outcome.duplicates,
        "unknown_assets": outcome.unknown_assets,
        "days": outcome.days,
        "windows_processed": processed.windows,
    }
