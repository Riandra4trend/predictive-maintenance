"""True process values of one asset from its load, running state, ambient temperature and fault effects.

Bearing temperature follows a first-order thermal lag (about 40 minutes while running, 75 minutes while cooling
down), so it trails load changes and starts. A start shows a short current inrush, a flow ramp and a vibration
burst. A stopped machine reads zero flow and current, background vibration and its static pressure, and its
bearing cools to ambient.
"""

from __future__ import annotations

import numpy as np

from .catalogue import AssetSpec, Signal
from .clock import BoolArray, FloatArray, IntArray, ar1
from .machine_faults import FaultEffects
from .operation import OperatingProfile
from .shapes import current_shape, pressure_running, temperature_shape, vibration_shape

TAU_RUNNING_MINUTES = 40.0
TAU_STOPPED_MINUTES = 75.0
FLOW_RAMP = (0.35, 0.75, 0.95)
CURRENT_INRUSH = (1.8, 1.25, 1.05)
VIBRATION_START = (1.6, 1.3, 1.1)


def start_indices(running: BoolArray) -> IntArray:
    return np.asarray(np.flatnonzero(running[1:] & ~running[:-1]) + 1, dtype=np.int64)


def _start_profile(running: BoolArray, factors: tuple[float, ...]) -> FloatArray:
    multiplier = np.ones(running.shape[0], dtype=np.float64)
    for start in start_indices(running):
        for offset, factor in enumerate(factors):
            if start + offset < running.shape[0] and running[start + offset]:
                multiplier[start + offset] *= factor
    return multiplier


def thermal_lag(target: FloatArray, running: BoolArray, sample_seconds: int) -> FloatArray:
    keep_running = np.exp(-sample_seconds / (TAU_RUNNING_MINUTES * 60.0))
    keep_stopped = np.exp(-sample_seconds / (TAU_STOPPED_MINUTES * 60.0))
    keep = np.where(running, keep_running, keep_stopped)
    out = np.empty_like(target)
    level = float(target[0])
    for index in range(target.shape[0]):
        level = float(target[index]) + (level - float(target[index])) * float(keep[index])
        out[index] = level
    return out


def true_signals(
    spec: AssetSpec,
    profile: OperatingProfile,
    ambient: FloatArray,
    effects: FaultEffects,
    rng: np.random.Generator,
    sample_seconds: int,
) -> dict[Signal, FloatArray]:
    n = profile.load.shape[0]
    run, load, kind = profile.running, profile.load, spec.asset_type
    flow_noise = 1.0 + effects.flow_noise * rng.standard_normal(n)
    flow = spec.rated_flow * load * effects.flow_mult * flow_noise * _start_profile(run, FLOW_RAMP)
    current = spec.rated_current * current_shape(kind, load) * effects.current_mult
    current = current * _start_profile(run, CURRENT_INRUSH)
    wander = 1.0 + ar1(n, 0.98, 0.025, rng)
    healthy_vibration = spec.vib_base * vibration_shape(kind, load) * wander * _start_profile(run, VIBRATION_START)
    vibration = (healthy_vibration + effects.vib_add) * (1.0 + effects.vib_noise * rng.standard_normal(n))
    background = spec.vib_background * (1.0 + 0.15 * rng.standard_normal(n))
    pressure = pressure_running(kind, load, spec.rated_pressure, spec.static_pressure) + effects.pressure_add
    pressure = pressure + effects.pressure_noise * rng.standard_normal(n)
    heating = spec.temp_rise * temperature_shape(kind, load) + effects.temp_add
    target = ambient + np.where(run, heating, 0.0)
    return {
        Signal.VIBRATION: np.where(run, np.maximum(vibration, spec.vib_background), np.abs(background)),
        Signal.BEARING_TEMP: thermal_lag(np.asarray(target, dtype=np.float64), run, sample_seconds),
        Signal.MOTOR_CURRENT: np.where(run, current, 0.0),
        Signal.DISCHARGE_PRESSURE: np.where(run, pressure, spec.static_pressure),
        Signal.FLOW: np.where(run, np.maximum(flow, 0.0), 0.0),
    }
