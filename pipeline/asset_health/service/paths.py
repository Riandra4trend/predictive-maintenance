"""Where the pipeline keeps its data: the reading lake, the warehouse file and the per-asset runtimes."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from ..version import REPOSITORY_ROOT

DATA_DIR_ENV = "ASSET_HEALTH_DATA_DIR"
DEFAULT_DATA_DIR = REPOSITORY_ROOT / "data"
REPORT_PATH = REPOSITORY_ROOT / "docs" / "results" / "evaluation-synthetic.json"


@dataclass(frozen=True)
class DataPaths:
    root: Path

    @classmethod
    def from_env(cls) -> DataPaths:
        configured = os.environ.get(DATA_DIR_ENV, "").strip()
        return cls(Path(configured) if configured else DEFAULT_DATA_DIR)

    @property
    def lake(self) -> Path:
        return self.root / "lake" / "readings"

    @property
    def warehouse(self) -> Path:
        return self.root / "warehouse.duckdb"

    @property
    def runtime(self) -> Path:
        return self.root / "runtime"

    def runtime_file(self, asset_id: str) -> Path:
        return self.runtime / f"{asset_id}.joblib"
