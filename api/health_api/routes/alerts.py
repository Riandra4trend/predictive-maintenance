"""The alert inbox: list and filter alerts, read one with its timeline, acknowledge and resolve with a verdict."""

from __future__ import annotations

from typing import Annotated, Any

from asset_health.errors import AlertNotFoundError
from asset_health.service.actions import acknowledge_alert, resolve_alert
from asset_health.storage.alerts_repo import get_alert, list_alerts
from asset_health.storage.assets_repo import plant_facts
from fastapi import APIRouter, Depends, Path, Query

from ..schemas import ALERT_ID, ASSET_ID, AcknowledgeRequest, AlertKindFilter, AlertStatus, ResolveRequest
from ..services import Services, services

router = APIRouter(prefix="/api/alerts", tags=["alerts"])
AlertIdPath = Annotated[str, Path(pattern=ALERT_ID)]
STATUS_WHERE = {
    AlertStatus.ACTIVE: "workflow <> 'resolved'",
    AlertStatus.NEW: "workflow = 'new'",
    AlertStatus.ACKNOWLEDGED: "workflow = 'acknowledged'",
    AlertStatus.RESOLVED: "workflow = 'resolved'",
    AlertStatus.ALL: "TRUE",
}


def _now(held: Services) -> float:
    return float(plant_facts(held.warehouse()).get("as_of", "0"))


@router.get("")
def alerts(
    held: Annotated[Services, Depends(services)],
    status: AlertStatus = AlertStatus.ACTIVE,
    kind: AlertKindFilter = AlertKindFilter.ALL,
    asset_id: Annotated[str | None, Query(pattern=ASSET_ID)] = None,
    limit: Annotated[int, Query(ge=1, le=1000)] = 300,
) -> dict[str, Any]:
    clauses, parameters = [STATUS_WHERE[status]], []
    if kind is not AlertKindFilter.ALL:
        clauses.append("kind = ?")
        parameters.append(str(kind))
    if asset_id is not None:
        clauses.append("asset_id = ?")
        parameters.append(asset_id)
    rows = list_alerts(held.warehouse(), " AND ".join(clauses), parameters, limit)
    return {"items": rows, "count": len(rows)}


@router.get("/{alert_id}")
def alert(alert_id: AlertIdPath, held: Annotated[Services, Depends(services)]) -> dict[str, Any]:
    found = get_alert(held.warehouse(), alert_id)
    if found is None:
        raise AlertNotFoundError("no such alert", {"alert_id": alert_id})
    return found


@router.post("/{alert_id}/acknowledge")
def acknowledge(
    alert_id: AlertIdPath, body: AcknowledgeRequest, held: Annotated[Services, Depends(services)]
) -> dict[str, Any]:
    return acknowledge_alert(held.paths, held.warehouse(), alert_id, body.by, _now(held))


@router.post("/{alert_id}/resolve")
def resolve(
    alert_id: AlertIdPath, body: ResolveRequest, held: Annotated[Services, Depends(services)]
) -> dict[str, Any]:
    return resolve_alert(
        held.paths, held.warehouse(), alert_id, body.verdict, body.by, _now(held), body.finding, body.note
    )
