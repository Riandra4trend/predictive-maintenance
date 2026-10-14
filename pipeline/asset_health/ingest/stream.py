"""Streaming ingestion: an asyncio consumer that turns telemetry messages into stored readings and closed windows.

Messages arrive out of order and sometimes twice. The consumer validates each one (the topic must agree with the
payload), drops exact duplicates, buffers samples per asset and keeps a watermark: the latest event time seen minus
the allowed lateness. When the watermark passes the end of a window, that window is closed for every asset and
handed to the sink, which runs the same processor as the batch path. A sample older than an already closed window
is late: it is still stored, but the closed window is not reprocessed. Readings reach the lake in micro-batches.
The broker is an adapter, so an MQTT client can replace the in-memory one without touching the consumer.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator, Iterable
from dataclasses import dataclass, field
from typing import Protocol

from pydantic import ValidationError

from ..config import PipelineConfig
from ..contracts import AMBIENT_SIGNAL, SITE_ASSET_ID, Reading
from ..features.grid import WindowGrid, align_down
from ..storage.lake import ReadingLake
from .buffer import WindowBuffer

log = logging.getLogger("asset_health.stream")
YIELD_EVERY = 1000


@dataclass(frozen=True)
class Message:
    topic: str
    payload: str


class Broker(Protocol):
    def messages(self) -> AsyncIterator[Message]: ...


class WindowSink(Protocol):
    def on_window(self, asset_id: str, grid: WindowGrid) -> None: ...


class InMemoryBroker:
    """A deterministic broker for tests and the demo: delivers a fixed list of messages in order."""

    def __init__(self, messages: Iterable[Message]) -> None:
        self._messages = list(messages)

    async def messages(self) -> AsyncIterator[Message]:
        for index, message in enumerate(self._messages):
            if index % YIELD_EVERY == 0:
                await asyncio.sleep(0)
            yield message


@dataclass
class StreamStats:
    received: int = 0
    stored: int = 0
    duplicates: int = 0
    late: int = 0
    invalid: int = 0
    unknown: int = 0
    windows: int = 0
    rejected_topics: list[str] = field(default_factory=list)


def topic_matches(topic: str, reading: Reading) -> bool:
    parts = topic.split("/")
    return len(parts) == 5 and parts[0] == "plant" and parts[3] == reading.asset_id and parts[4] == reading.signal


class StreamConsumer:
    def __init__(
        self,
        broker: Broker,
        lake: ReadingLake,
        sink: WindowSink,
        assets: set[str],
        start: float,
        config: PipelineConfig,
        lateness_seconds: float = 600.0,
        flush_size: int = 20000,
    ) -> None:
        self.broker = broker
        self.lake = lake
        self.sink = sink
        self.assets = assets
        self.config = config
        self.lateness = lateness_seconds
        self.buffer = WindowBuffer(assets, align_down(start, config.window_seconds), config, flush_size)
        self.stats = StreamStats()

    def _accept(self, message: Message) -> Reading | None:
        try:
            reading = Reading.model_validate_json(message.payload)
        except ValidationError:
            self.stats.invalid += 1
            return None
        if not topic_matches(message.topic, reading):
            self.stats.invalid += 1
            self.stats.rejected_topics = [*self.stats.rejected_topics[-9:], message.topic]
            return None
        if reading.asset_id not in self.assets and reading.asset_id != SITE_ASSET_ID:
            self.stats.unknown += 1
            return None
        if reading.asset_id == SITE_ASSET_ID and reading.signal != AMBIENT_SIGNAL:
            self.stats.invalid += 1
            return None
        return reading

    def _close_ready(self, watermark: float) -> None:
        for asset_id, grid in self.buffer.close_until(watermark):
            self.sink.on_window(asset_id, grid)
            self.stats.windows += 1

    async def run(self, until: float | None = None) -> StreamStats:
        """Consume until the broker is drained; ``until`` closes the last windows of a finite replay."""
        newest = float("-inf")
        async for message in self.broker.messages():
            self.stats.received += 1
            reading = self._accept(message)
            if reading is None:
                continue
            outcome = self.buffer.add(reading)
            self.stats.duplicates += outcome == WindowBuffer.DUPLICATE
            self.stats.late += outcome == WindowBuffer.LATE
            newest = max(newest, reading.ts.timestamp())
            if self.buffer.pending >= self.buffer.flush_size:
                self.stats.stored += self.buffer.flush(self.lake)
            self._close_ready(newest - self.lateness)
        self.stats.stored += self.buffer.flush(self.lake)
        if until is not None:
            self._close_ready(until)
        log.info(
            "stream drained",
            extra={
                "received": self.stats.received,
                "windows": self.stats.windows,
                "late": self.stats.late,
                "duplicates": self.stats.duplicates,
            },
        )
        return self.stats
