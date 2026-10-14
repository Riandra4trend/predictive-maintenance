"""Retrain an asset's model on the baseline that technician verdicts allow.

The new model is fitted on the stored steady windows that pass the baseline policy (no unresolved alerts, no
confirmed or sensor faults, false alarms only after their follow-up), gets the next version number, and replaces
the old one inside the runtime, which keeps its carried state. The rest-check baseline is kept from the previous
model, because settled shutdown windows are not stored.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from ..alerts.feedback import baseline_mask
from ..config import PipelineConfig
from ..detection.model import TrainingSet, fit_asset_model
from ..processing.training import noise_floor
from ..storage.alerts_repo import list_alerts
from ..storage.assets_repo import save_asset
from ..storage.warehouse import FEATURE_COLUMNS, Warehouse
from ..storage.windows_repo import baseline_features
from .paths import DataPaths
from .runtime import asset_lock, load_runtime, save_runtime


@dataclass(frozen=True)
class RetrainOutcome:
    asset_id: str
    previous_version: int
    version: int
    windows: int
    excluded: int


def retrain_asset(
    paths: DataPaths, warehouse: Warehouse, asset_id: str, now_ms: float, position: int, config: PipelineConfig
) -> RetrainOutcome:
    columns = baseline_features(warehouse, asset_id)
    starts = np.asarray(columns.get("start_ms", np.empty(0)), dtype=np.float64)
    alerts = list_alerts(warehouse, "asset_id = ?", [asset_id], limit=10_000)
    keep = baseline_mask(starts, asset_id, alerts, now_ms, config.window_seconds * 1000.0)
    features = np.column_stack([np.asarray(columns[name], dtype=np.float64) for name in FEATURE_COLUMNS])[keep]
    with asset_lock(asset_id):
        processor = load_runtime(paths, asset_id)
        previous = processor.model
        training = TrainingSet(features, starts[keep] / 1000.0, np.empty((0, 5)))
        model = fit_asset_model(asset_id, training, noise_floor(processor.profile), config, previous.version + 1)
        model = replace(model, rest=previous.rest)
        processor.adopt(model)
        save_runtime(paths, processor)
    save_asset(warehouse, processor.profile, position, model)
    return RetrainOutcome(asset_id, previous.version, model.version, int(keep.sum()), int((~keep).sum()))
