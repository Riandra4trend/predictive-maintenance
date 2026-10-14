"""Per-asset sample buffers for the streaming consumer, closed one window at a time for every asset together.

A sample belongs to the window of its nominal slot (its timestamp rounded to the sample grid), the same rule the
batch grid uses, so a sample stamped a few seconds before a window boundary is not lost between two windows.
"""

from __future__ import annotations

from collections.abc import Iterator

import numpy as np

from ..config import PipelineConfig
from ..contracts import SIGNALS, SITE_ASSET_ID, Reading, Signal
from ..features.grid import SignalSamples, WindowGrid, build_grid
from ..storage.lake import ReadingBatch, ReadingLake

Sample = tuple[float, float, int]


def _samples(rows: list[Sample]) -> SignalSamples:
    if not rows:
        return SignalSamples.empty()
    data = np.array(rows, dtype=np.float64)
    return SignalSamples(ts=data[:, 0], value=data[:, 1], quality=data[:, 2].astype(np.int8))


class WindowBuffer:
    ACCEPTED, DUPLICATE, LATE = 0, 1, 2

    def __init__(self, assets: set[str], first_start: float, config: PipelineConfig, flush_size: int) -> None:
        self.assets = sorted(assets)
        self.config = config
        self.flush_size = flush_size
        self.next_start = first_start
        self.samples: dict[str, dict[str, list[Sample]]] = {a: {str(s): [] for s in SIGNALS} for a in self.assets}
        self.ambient: list[Sample] = []
        self.seen: set[tuple[str, str, int]] = set()
        self._pending: list[tuple[str, str, float, float, int]] = []

    @property
    def pending(self) -> int:
        return len(self._pending)

    def nominal(self, ts: float) -> float:
        """The sample's slot on the grid: windows are assigned by it, exactly as the batch grid places samples."""
        return round(ts / self.config.sample_seconds) * self.config.sample_seconds

    def add(self, reading: Reading) -> int:
        ts = reading.ts.timestamp()
        key = (reading.asset_id, reading.signal, round(ts * 1000))
        if key in self.seen:
            return self.DUPLICATE
        self.seen.add(key)
        self._pending.append((reading.asset_id, reading.signal, ts, reading.value, reading.quality))
        if self.nominal(ts) < self.next_start:
            return self.LATE
        sample = (ts, reading.value, reading.quality)
        if reading.asset_id == SITE_ASSET_ID:
            self.ambient.append(sample)
        else:
            self.samples[reading.asset_id][reading.signal].append(sample)
        return self.ACCEPTED

    def flush(self, lake: ReadingLake) -> int:
        if not self._pending:
            return 0
        assets, signals, ts, values, quality = zip(*self._pending, strict=True)
        batch = ReadingBatch(
            np.array(assets, dtype=object),
            np.array(signals, dtype=object),
            np.array(ts, dtype=np.float64),
            np.array(values, dtype=np.float64),
            np.array(quality, dtype=np.int8),
        )
        lake.append(batch)
        self._pending = []
        return batch.size

    def _take(self, rows: list[Sample], end: float) -> tuple[list[Sample], list[Sample]]:
        return (
            [row for row in rows if self.nominal(row[0]) < end],
            [row for row in rows if self.nominal(row[0]) >= end],
        )

    def close_until(self, watermark: float) -> Iterator[tuple[str, WindowGrid]]:
        width = self.config.window_seconds
        while self.next_start + width <= watermark:
            start, end = self.next_start, self.next_start + width
            inside, self.ambient = self._take(self.ambient, end)
            ambient = _samples(inside)
            for asset_id in self.assets:
                window: dict[Signal, SignalSamples] = {}
                for signal in SIGNALS:
                    taken, self.samples[asset_id][str(signal)] = self._take(self.samples[asset_id][str(signal)], end)
                    window[signal] = _samples(taken)
                yield asset_id, build_grid(window, ambient, start, end, self.config)
            self.next_start = end
            self.seen = {key for key in self.seen if key[2] >= end * 1000 - width * 1000}
