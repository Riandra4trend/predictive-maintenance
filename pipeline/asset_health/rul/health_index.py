"""Health indicator and degradation onset.

The health indicator is vibration at the reference load, in mm/s, so it is comparable with the vibration limit
across load changes: the window's mean vibration, minus what the healthy machine shows at the window's motor
current (the redundancy model's vibration curve), plus what it shows at its typical current. A fan's vibration
rises continuously with speed, so a curve takes load out better than one baseline per load band; the band
baseline is the fallback when the current reading is unusable. A one-sided CUSUM on the standardised excess marks
the onset of a sustained rise; remaining life is only estimated after an onset, never on a healthy machine.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..arrays import FloatArray, IntArray
from ..contracts import SIGNAL_INDEX, Signal
from ..detection.model import AssetModel
from ..quality.redundancy import CurrentFit

VIB = SIGNAL_INDEX[Signal.VIBRATION]


def expected_vibration(fit: CurrentFit | None, current: FloatArray) -> FloatArray:
    if fit is None:
        return np.full(current.shape[0], np.nan)
    low, high = fit.current_range
    with np.errstate(invalid="ignore"):
        inside = np.isfinite(current) & (current >= low) & (current <= high)
    return np.asarray(np.where(inside, np.polyval(fit.coefficients, current), np.nan), dtype=np.float64)


def health_index(
    vibration_mean: FloatArray, current_mean: FloatArray, regime: IntArray, model: AssetModel
) -> FloatArray:
    expected = expected_vibration(model.redundancy.fits.get(VIB), current_mean)
    band = np.full(vibration_mean.shape[0], np.nan)
    for code, value in model.vib_baseline.items():
        band[regime == code] = value
    baseline = np.where(np.isfinite(expected), expected, band)
    return np.asarray(np.where(regime >= 0, vibration_mean - baseline + model.hi_reference, np.nan), dtype=np.float64)


@dataclass
class Cusum:
    """One-sided CUSUM: S = max(0, S + z - k), alarm when S > h; the onset is the last time S was zero."""

    drift: float
    limit: float
    total: float = 0.0
    last_zero: float | None = None
    onset: float | None = None

    def update(self, at: float, z: float) -> float | None:
        if not np.isfinite(z):
            return self.onset
        self.total = max(0.0, self.total + z - self.drift)
        if self.total == 0.0:
            self.last_zero = at
            self.onset = None
        elif self.total > self.limit and self.onset is None:
            self.onset = self.last_zero if self.last_zero is not None else at
        return self.onset
