"""Per-asset runtimes: each asset's processor (model plus all carried state) pickled between runs.

The API loads a runtime only for the request that needs it and writes it back afterwards, so a restart resumes
exactly where processing stopped and the API never holds every model in memory at once. The files are written by
this pipeline only and read back by it; they are not an exchange format.
"""

from __future__ import annotations

import os
import threading
from pathlib import Path

import joblib

from ..errors import ModelNotFoundError
from ..processing.processor import AssetProcessor
from .paths import DataPaths

_locks: dict[str, threading.Lock] = {}
_guard = threading.Lock()


def asset_lock(asset_id: str) -> threading.Lock:
    with _guard:
        return _locks.setdefault(asset_id, threading.Lock())


def save_runtime(paths: DataPaths, processor: AssetProcessor) -> Path:
    target = paths.runtime_file(processor.profile.asset_id)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(".tmp")
    joblib.dump(processor, temporary, compress=3)
    os.replace(temporary, target)
    return target


def load_runtime(paths: DataPaths, asset_id: str) -> AssetProcessor:
    source = paths.runtime_file(asset_id)
    if not source.exists():
        raise ModelNotFoundError("no runtime for this asset", {"asset_id": asset_id})
    processor = joblib.load(source)
    if not isinstance(processor, AssetProcessor):
        raise ModelNotFoundError("runtime file does not hold a processor", {"asset_id": asset_id})
    return processor
