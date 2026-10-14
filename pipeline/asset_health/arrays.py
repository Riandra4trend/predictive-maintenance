"""Array aliases and NaN-tolerant reductions that stay quiet on empty or all-missing slices."""

from __future__ import annotations

import warnings
from collections.abc import Callable
from typing import Any

import numpy as np
from numpy.typing import NDArray

FloatArray = NDArray[np.float64]
BoolArray = NDArray[np.bool_]
IntArray = NDArray[np.int64]
Int8Array = NDArray[np.int8]


def quiet(function: Callable[..., Any], *args: Any, **kwargs: Any) -> FloatArray:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        return np.asarray(function(*args, **kwargs), dtype=np.float64)


def nanmean(values: FloatArray, axis: int | None = None) -> FloatArray:
    return quiet(np.nanmean, values, axis=axis)


def nanmedian(values: FloatArray, axis: int | None = None, keepdims: bool = False) -> FloatArray:
    return quiet(np.nanmedian, values, axis=axis, keepdims=keepdims)


def nanstd(values: FloatArray, axis: int | None = None) -> FloatArray:
    return quiet(np.nanstd, values, axis=axis)


def nanmin(values: FloatArray, axis: int | None = None) -> FloatArray:
    return quiet(np.nanmin, values, axis=axis)


def nanmax(values: FloatArray, axis: int | None = None) -> FloatArray:
    return quiet(np.nanmax, values, axis=axis)


def nanpercentile(values: FloatArray, q: float, axis: int | None = None) -> FloatArray:
    return quiet(np.nanpercentile, values, q, axis=axis)


def robust_sd(values: FloatArray, floor: float = 1e-9) -> float:
    finite = values[np.isfinite(values)]
    if finite.size == 0:
        return floor
    mad = float(np.median(np.abs(finite - np.median(finite))))
    return max(1.4826 * mad, floor)


def unmask(columns: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    """DuckDB returns NULLs as masked arrays; turn them into NaN (numbers) or None (everything else)."""
    out: dict[str, np.ndarray] = {}
    for name, column in columns.items():
        if not isinstance(column, np.ma.MaskedArray):
            out[name] = np.asarray(column)
        elif np.issubdtype(column.dtype, np.number) or column.dtype == np.bool_:
            out[name] = np.ma.filled(column.astype(np.float64), np.nan)
        else:
            out[name] = np.ma.filled(column.astype(object), None)
    return out
