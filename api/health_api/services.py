"""What a request needs: the warehouse, the reading lake, the data paths and the pipeline settings.

The warehouse opens on first use, so the API starts (and answers its health check) before any plant has been
built; until then data endpoints answer ``warehouse_not_ready``.
"""

from __future__ import annotations

import os
import threading
from dataclasses import dataclass, field
from pathlib import Path

from asset_health.config import PipelineConfig
from asset_health.errors import WarehouseNotReadyError
from asset_health.service.paths import DataPaths
from asset_health.storage.lake import ReadingLake
from asset_health.storage.warehouse import Warehouse
from asset_health.version import REPOSITORY_ROOT
from fastapi import Request

WEB_DIST_ENV = "WEB_DIST_DIR"


def web_dist() -> Path:
    configured = os.environ.get(WEB_DIST_ENV, "").strip()
    return Path(configured) if configured else REPOSITORY_ROOT / "web" / "dist"


@dataclass
class Services:
    paths: DataPaths
    config: PipelineConfig = field(default_factory=PipelineConfig)
    _warehouse: Warehouse | None = None
    _lock: threading.Lock = field(default_factory=threading.Lock)

    @property
    def ready(self) -> bool:
        return self.paths.warehouse.exists()

    def warehouse(self) -> Warehouse:
        with self._lock:
            if self._warehouse is None:
                if not self.ready:
                    raise WarehouseNotReadyError("no warehouse", {"path": self.paths.warehouse.name})
                self._warehouse = Warehouse(self.paths.warehouse)
            return self._warehouse

    def lake(self) -> ReadingLake:
        return ReadingLake(self.paths.lake)

    def close(self) -> None:
        with self._lock:
            if self._warehouse is not None:
                self._warehouse.close()
                self._warehouse = None


def services(request: Request) -> Services:
    held = request.app.state.services
    assert isinstance(held, Services)
    return held
