"""The Asset Health Monitor API, and the built web app served from the same origin.

Run with ``npm run api``. ``GET /health`` answers before any plant is built; data endpoints answer
``warehouse_not_ready`` until ``npm run demo`` has built the synthetic plant.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any

from asset_health.logs import configure_logging
from asset_health.service.paths import DataPaths
from asset_health.storage.assets_repo import plant_facts
from asset_health.version import app_version
from fastapi import Depends, FastAPI
from fastapi.responses import FileResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from .errors import install_error_handlers
from .request_context import RequestContextMiddleware
from .routes import alerts, assets, plant
from .services import Services, services, web_dist

SERVICE = "asset-health-api"
STATUS_OK = "ok"
INDEX = "index.html"
API_PREFIX = "api/"


def _health(held: Services) -> dict[str, Any]:
    body: dict[str, Any] = {
        "status": STATUS_OK,
        "service": SERVICE,
        "version": app_version(),
        "warehouse": "ready" if held.ready else "missing",
    }
    if held.ready:
        body["as_of"] = int(float(plant_facts(held.warehouse()).get("as_of", "0")) * 1000)
    return body


def _mount_web(app: FastAPI, dist: Path) -> None:
    if not (dist / INDEX).exists():
        return

    @app.get("/{path:path}", include_in_schema=False)
    def web(path: str) -> FileResponse:
        if path.startswith(API_PREFIX):
            raise StarletteHTTPException(status_code=404)
        candidate = (dist / path).resolve()
        inside = candidate.is_relative_to(dist.resolve())
        return FileResponse(candidate if inside and candidate.is_file() else dist / INDEX)


def create_app(paths: DataPaths | None = None, dist: Path | None = None) -> FastAPI:
    held = Services(paths or DataPaths.from_env())

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        configure_logging(SERVICE)
        yield
        held.close()

    app = FastAPI(title="Asset Health Monitor API", version=app_version(), lifespan=lifespan)
    app.state.services = held
    app.add_middleware(RequestContextMiddleware)
    install_error_handlers(app)

    @app.get("/health", tags=["system"])
    def health(current: Annotated[Services, Depends(services)]) -> dict[str, Any]:
        return _health(current)

    app.include_router(plant.router)
    app.include_router(assets.router)
    app.include_router(alerts.router)
    _mount_web(app, dist or web_dist())
    return app


app = create_app()
