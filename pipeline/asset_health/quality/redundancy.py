"""Analytical redundancy: what each signal should read given the motor current, learned on healthy history.

Motor current is the anchor because current transformers rarely drift and every other signal follows load: flow
and head along the pump or fan curve, bearing temperature rise with friction heat, vibration with hydraulic
forces. A sensor that drifts moves its own residual while the other residuals stay put, and its scatter within a
window stays what it was. A machine fault moves several at once (cavitation lowers head and flow, raises
vibration and makes all three noisy; a worn bearing raises vibration before temperature), which is what tells the
two apart. The model therefore also keeps each signal's healthy within-window scatter.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..arrays import FloatArray, robust_sd
from ..contracts import SIGNAL_INDEX, Signal
from ..features.extract import FEATURES

CURRENT_FEATURE = FEATURES.index("motor_current.mean")
TARGETS: dict[int, int] = {
    SIGNAL_INDEX[Signal.VIBRATION]: FEATURES.index("vibration_rms.mean"),
    SIGNAL_INDEX[Signal.BEARING_TEMP]: FEATURES.index("bearing_temp.rise"),
    SIGNAL_INDEX[Signal.DISCHARGE_PRESSURE]: FEATURES.index("discharge_pressure.mean"),
    SIGNAL_INDEX[Signal.FLOW]: FEATURES.index("flow.mean"),
}
SPREADS: dict[int, int] = {
    SIGNAL_INDEX[Signal.VIBRATION]: FEATURES.index("vibration_rms.std"),
    SIGNAL_INDEX[Signal.DISCHARGE_PRESSURE]: FEATURES.index("discharge_pressure.std"),
    SIGNAL_INDEX[Signal.FLOW]: FEATURES.index("flow.std"),
}
DEGREE = 3
MIN_ROWS = 20


@dataclass(frozen=True)
class CurrentFit:
    coefficients: FloatArray
    sigma: float
    current_range: tuple[float, float]


@dataclass(frozen=True)
class Spread:
    median: float
    sigma: float


@dataclass(frozen=True)
class RedundancyModel:
    fits: dict[int, CurrentFit]
    spreads: dict[int, Spread]

    def spread_residuals(self, features: FloatArray) -> FloatArray:
        """How unusual each signal's within-window scatter is [rows, 5]; NaN where it is not tracked."""
        out = np.full((features.shape[0], 5), np.nan)
        for signal, spread in self.spreads.items():
            out[:, signal] = (features[:, SPREADS[signal]] - spread.median) / spread.sigma
        return out

    def residuals(self, features: FloatArray) -> FloatArray:
        """Standardised residual per signal [rows, 5]; NaN where it cannot be computed."""
        out = np.full((features.shape[0], 5), np.nan)
        current = features[:, CURRENT_FEATURE]
        for signal, fit in self.fits.items():
            low, high = fit.current_range
            inside = np.isfinite(current) & (current >= low) & (current <= high)
            predicted = np.polyval(fit.coefficients, current)
            values = (features[:, TARGETS[signal]] - predicted) / fit.sigma
            out[:, signal] = np.where(inside, values, np.nan)
        return out


def fit_redundancy(features: FloatArray) -> RedundancyModel:
    fits: dict[int, CurrentFit] = {}
    current = features[:, CURRENT_FEATURE]
    for signal, column in TARGETS.items():
        target = features[:, column]
        usable = np.isfinite(current) & np.isfinite(target)
        if usable.sum() < MIN_ROWS:
            continue
        x, y = current[usable], target[usable]
        degree = DEGREE if np.ptp(x) > 0.05 else 1
        coefficients = np.polyfit(x, y, degree)
        sigma = robust_sd(y - np.polyval(coefficients, x), floor=1e-6)
        span = float(np.ptp(x))
        fits[signal] = CurrentFit(
            np.asarray(coefficients, dtype=np.float64),
            sigma,
            (float(x.min()) - 0.1 * span, float(x.max()) + 0.1 * span),
        )
    spreads = {
        signal: Spread(float(np.median(values)), robust_sd(values, floor=1e-6))
        for signal, column in SPREADS.items()
        if (values := features[:, column][np.isfinite(features[:, column])]).size >= MIN_ROWS
    }
    return RedundancyModel(fits, spreads)
