"""How each healthy signal depends on load for each asset type, as a fraction of its rated value.

Pumps run at fixed speed on a throttled head curve, compressors modulate their inlet, and fans follow the fan
laws on a variable-speed drive. ``load`` is the flow fraction (pumps, compressors) or speed fraction (fans).
"""

from __future__ import annotations

import numpy as np

from .catalogue import AssetType
from .clock import FloatArray


def _as_float(values: FloatArray) -> FloatArray:
    return np.asarray(values, dtype=np.float64)


def current_shape(asset_type: AssetType, load: FloatArray) -> FloatArray:
    if asset_type is AssetType.PUMP:
        return _as_float(0.55 + 0.45 * load)
    if asset_type is AssetType.COMPRESSOR:
        return _as_float(0.40 + 0.60 * load)
    return _as_float(0.12 + 0.88 * load**3)


def vibration_shape(asset_type: AssetType, load: FloatArray) -> FloatArray:
    if asset_type is AssetType.PUMP:
        return _as_float(1.0 + 1.2 * (load - 0.9) ** 2)
    if asset_type is AssetType.COMPRESSOR:
        return _as_float(0.85 + 0.20 * load)
    return _as_float(0.30 + 0.70 * load**1.5)


def pressure_running(asset_type: AssetType, load: FloatArray, rated: float, static: float) -> FloatArray:
    if asset_type is AssetType.PUMP:
        return _as_float(static + rated * (1.0 - 0.30 * load**2))
    if asset_type is AssetType.COMPRESSOR:
        return _as_float(rated + 0.35 * (1.0 - load))
    return _as_float(rated * load**2)


def temperature_shape(asset_type: AssetType, load: FloatArray) -> FloatArray:
    if asset_type is AssetType.PUMP:
        return _as_float(0.60 + 0.40 * load)
    if asset_type is AssetType.COMPRESSOR:
        return _as_float(0.50 + 0.50 * load)
    return _as_float(0.35 + 0.65 * load)
