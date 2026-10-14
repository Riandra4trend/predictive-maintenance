"""Small hand-made assets and windows for fast, exact pipeline tests."""

from __future__ import annotations

import numpy as np
from asset_health.config import PipelineConfig
from asset_health.contracts import SIGNALS, AssetProfile, Signal, SignalProfile
from asset_health.features.grid import WindowGrid

CONFIG = PipelineConfig()
SLOTS = CONFIG.slots
ORIGIN = 1_788_220_800.0
VIB, TEMP, CURRENT, PRESSURE, FLOW = range(5)


def profile(asset_id: str = "P-900") -> AssetProfile:
    def signal(unit: str, high: float, resolution: float, floor: float, rail_ok: bool) -> SignalProfile:
        return SignalProfile(
            unit=unit, low=0.0, high=high, resolution=resolution, noise_floor=floor, rail_ok_when_stopped=rail_ok
        )

    return AssetProfile(
        asset_id=asset_id,
        name="Test pump",
        area="Test area",
        asset_type="pump",
        rated_current=100.0,
        rated_flow=100.0,
        vib_limit=7.1,
        vib_background=0.15,
        signals={
            Signal.VIBRATION: signal("mm/s", 25.0, 0.01, 0.05, False),
            Signal.BEARING_TEMP: signal("degC", 150.0, 0.1, 0.15, False),
            Signal.MOTOR_CURRENT: signal("A", 150.0, 0.1, 0.5, True),
            Signal.DISCHARGE_PRESSURE: signal("bar", 10.0, 0.01, 0.02, False),
            Signal.FLOW: signal("m3/h", 150.0, 0.1, 1.0, True),
        },
    )


def running_window(rng: np.random.Generator, load: float = 0.8, n: int = 1) -> np.ndarray:
    """Healthy running windows [n, 5, slots] whose signals follow the load like a pump."""
    shape = (n, SLOTS)
    values = np.empty((n, len(SIGNALS), SLOTS))
    values[:, VIB] = 2.0 + 0.6 * (load - 0.9) ** 2 + rng.normal(0, 0.06, shape)
    values[:, TEMP] = 28.0 + 30.0 * (0.6 + 0.4 * load) + rng.normal(0, 0.15, shape)
    values[:, CURRENT] = 100.0 * (0.55 + 0.45 * load) + rng.normal(0, 0.6, shape)
    values[:, PRESSURE] = 1.3 + 4.2 * (1 - 0.3 * load**2) + rng.normal(0, 0.02, shape)
    values[:, FLOW] = 100.0 * load + rng.normal(0, 0.8, shape)
    return values


def stopped_window(rng: np.random.Generator, n: int = 1) -> np.ndarray:
    shape = (n, SLOTS)
    values = np.empty((n, len(SIGNALS), SLOTS))
    values[:, VIB] = np.abs(0.15 + rng.normal(0, 0.02, shape))
    values[:, TEMP] = 28.0 + rng.normal(0, 0.15, shape)
    values[:, CURRENT] = np.abs(rng.normal(0, 0.2, shape))
    values[:, PRESSURE] = 1.3 + rng.normal(0, 0.02, shape)
    values[:, FLOW] = 0.0
    return values


def grid(values: np.ndarray, ambient: float = 28.0) -> WindowGrid:
    n = values.shape[0]
    return WindowGrid(
        starts=ORIGIN + np.arange(n) * CONFIG.window_seconds,
        values=np.round(values, 2),
        quality=np.zeros(values.shape, dtype=np.int8),
        ambient=np.full((n, SLOTS), ambient),
        sample_seconds=CONFIG.sample_seconds,
    )
