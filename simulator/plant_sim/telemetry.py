"""Telemetry messages as an edge gateway would publish them, in the order they would arrive.

One message per tag sample on ``plant/<site>/<area>/<asset>/<signal>`` with a JSON payload (see
``docs/mqtt-contract.md``). Network delay is a few seconds, about 2 percent of messages arrive minutes late and
out of order, and about 0.3 percent are delivered twice, as at-least-once delivery allows.
"""

from __future__ import annotations

import heapq
import json
import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime

import numpy as np

from .catalogue import AMBIENT_SIGNAL, SITE_ASSET_ID
from .clock import rng_for
from .plant import AssetRun, SignalSeries

LATE_SHARE = 0.02
DUPLICATE_SHARE = 0.003
SITE_AREA = "site"


@dataclass(frozen=True, order=True)
class Telemetry:
    arrival: float
    topic: str
    payload: str


def area_code(area: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", area.lower()).strip("-")


def iso_utc(epoch_seconds: float) -> str:
    return datetime.fromtimestamp(epoch_seconds, tz=UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _messages(
    site: str,
    area: str,
    asset_id: str,
    signal: str,
    series: SignalSeries,
    window: tuple[float, float],
    rng: np.random.Generator,
) -> list[Telemetry]:
    selected = np.flatnonzero((series.ts >= window[0]) & (series.ts < window[1]))
    delays = rng.exponential(1.5, selected.size)
    late = rng.random(selected.size) < LATE_SHARE
    delays[late] += rng.uniform(60.0, 400.0, int(late.sum()))
    topic = f"plant/{site}/{area}/{asset_id}/{signal}"
    out: list[Telemetry] = []
    for position, index in enumerate(selected):
        body = {
            "asset_id": asset_id,
            "signal": signal,
            "ts": iso_utc(float(series.ts[index])),
            "value": float(series.value[index]),
            "quality": int(series.quality[index]),
        }
        message = Telemetry(arrival=float(series.ts[index] + delays[position]), topic=topic, payload=json.dumps(body))
        out.append(message)
        if rng.random() < DUPLICATE_SHARE:
            out.append(
                Telemetry(arrival=message.arrival + float(rng.uniform(1.0, 30.0)), topic=topic, payload=message.payload)
            )
    return sorted(out)


def asset_telemetry(site: str, run: AssetRun, window: tuple[float, float], seed: int) -> list[Telemetry]:
    streams = [
        _messages(
            site,
            area_code(run.spec.area),
            run.spec.asset_id,
            str(signal),
            series,
            window,
            rng_for(seed, "telemetry", run.spec.asset_id, str(signal)),
        )
        for signal, series in run.signals.items()
    ]
    return list(heapq.merge(*streams))


def ambient_telemetry(site: str, series: SignalSeries, window: tuple[float, float], seed: int) -> list[Telemetry]:
    return _messages(site, SITE_AREA, SITE_ASSET_ID, AMBIENT_SIGNAL, series, window, rng_for(seed, "telemetry-site"))


def merge_arrivals(streams: Iterable[list[Telemetry]]) -> Iterator[Telemetry]:
    return heapq.merge(*streams)
