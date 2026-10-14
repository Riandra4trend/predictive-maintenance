"""Sensor health vocabulary. A higher code wins when several rules fire in one window."""

from __future__ import annotations

from enum import StrEnum


class SensorStatus(StrEnum):
    OK = "ok"
    GAP = "gap"
    SPIKES = "spikes"
    STUCK = "stuck"
    FLATLINE = "flatline"
    DRIFT = "drift"


STATUS_ORDER: tuple[SensorStatus, ...] = tuple(SensorStatus)
OK, GAP, SPIKES, STUCK, FLATLINE, DRIFT = range(len(STATUS_ORDER))
MASKING_CODES = frozenset({GAP, STUCK, FLATLINE, DRIFT})
ALERTING_CODES = frozenset({SPIKES, STUCK, FLATLINE, DRIFT})


def status_name(code: int) -> SensorStatus:
    return STATUS_ORDER[code]
