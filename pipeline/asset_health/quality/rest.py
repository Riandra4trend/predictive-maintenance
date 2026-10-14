"""Shutdowns double as a drift check: a machine at rest has a known reading on several instruments.

After a few hours stopped, bearing temperature settles close to ambient, vibration falls to the background of the
neighbouring machines and discharge pressure sits at its static level. The settled values seen in healthy history
set the expected reading and its tolerance; a settled reading outside it on consecutive windows is a sensor offset.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..arrays import FloatArray, robust_sd
from ..contracts import SIGNAL_INDEX, Signal

MIN_SETTLED_WINDOWS = 8
CHECKED: dict[int, tuple[float, float]] = {
    SIGNAL_INDEX[Signal.BEARING_TEMP]: (3.0, 4.0),
    SIGNAL_INDEX[Signal.VIBRATION]: (0.25, 5.0),
    SIGNAL_INDEX[Signal.DISCHARGE_PRESSURE]: (0.0, 5.0),
}


@dataclass(frozen=True)
class RestBaseline:
    expected: dict[int, float]
    tolerance: dict[int, float]

    @property
    def available(self) -> bool:
        return bool(self.expected)

    def offsets(self, readings: FloatArray) -> FloatArray:
        """How far each checked signal sits from its rest value, in tolerances (NaN where not checked)."""
        out = np.full(5, np.nan)
        for signal, expected in self.expected.items():
            out[signal] = abs(readings[signal] - expected) / self.tolerance[signal]
        return out


def fit_rest(settled: FloatArray, noise_floor: FloatArray) -> RestBaseline:
    """``settled`` holds one row per settled stopped window, with the temperature column as rise over ambient."""
    if settled.shape[0] < MIN_SETTLED_WINDOWS:
        return RestBaseline({}, {})
    expected: dict[int, float] = {}
    tolerance: dict[int, float] = {}
    for signal, (absolute, multiple) in CHECKED.items():
        values = settled[:, signal]
        values = values[np.isfinite(values)]
        if values.size < MIN_SETTLED_WINDOWS:
            continue
        expected[signal] = float(np.median(values))
        tolerance[signal] = max(absolute, multiple * robust_sd(values), 4.0 * float(noise_floor[signal]))
    return RestBaseline(expected, tolerance)
