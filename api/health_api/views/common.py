"""Small helpers shared by the API views."""

from __future__ import annotations

import math
from typing import Any

from asset_health.errors import UnknownAssetError
from asset_health.storage.assets_repo import assets
from asset_health.storage.warehouse import Warehouse


def finite(value: Any) -> float | None:
    if value is None:
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def as_of_ms(facts: dict[str, str]) -> int:
    return int(float(facts.get("as_of", "0")) * 1000)


def top_signal(contributions: dict[str, float]) -> str | None:
    return max(contributions, key=lambda name: contributions[name]) if contributions else None


def asset_row(warehouse: Warehouse, asset_id: str) -> dict[str, Any]:
    row = next((item for item in assets(warehouse) if item["asset_id"] == asset_id), None)
    if row is None:
        raise UnknownAssetError("unknown asset", {"asset_id": asset_id})
    return row


def numbers(values: Any) -> list[float | None]:
    return [finite(value) for value in values]
