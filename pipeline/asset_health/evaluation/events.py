"""Event-based detection metrics against injected ground truth.

A machine alert is a true alert when it opens on the faulty asset between the fault's onset and its end (the
repair, the trip at failure, or the end of the run); every other machine alert is a false alert, and one that
opens during an injected sensor fault is also counted as sensor-induced. A machine fault is detected when a true
alert opens for it. Lead time is how long before a bearing reached its vibration limit the alert opened; delay is
how long after onset. A sensor fault is rejected when no machine alert opens on its asset while it lasts (plus a
day), and identified when a sensor alert opens on the right signal while it lasts. A sensor alert that matches no
injected sensor fault (for example the instrument check that the first hours of cavitation can trigger) is a false
sensor alert.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from statistics import median

from ..demo.plant_adapter import TruthEpisode

HOUR = 3600.0
SENSOR_GRACE = 86400.0
MACHINE, SENSOR = "machine", "sensor"


@dataclass(frozen=True)
class AlertRecord:
    asset_id: str
    kind: str
    opened_at: float
    signal: str | None = None
    sensor_status: str | None = None


@dataclass(frozen=True)
class FaultTypeMetrics:
    fault: str
    injected: int
    detected: int
    median_delay_hours: float | None


@dataclass(frozen=True)
class DetectionMetrics:
    asset_days: float
    machine_faults: int
    detected: int
    machine_alerts: int
    true_alerts: int
    false_alerts: int
    sensor_induced_false_alerts: int
    sensor_faults: int
    sensor_rejected: int
    sensor_identified: int
    sensor_type_correct: int
    sensor_alerts: int
    false_sensor_alerts: int
    lead_hours: list[float] = field(default_factory=list)
    delay_hours: list[float] = field(default_factory=list)
    by_fault: list[FaultTypeMetrics] = field(default_factory=list)

    @property
    def recall(self) -> float:
        return self.detected / self.machine_faults if self.machine_faults else float("nan")

    @property
    def precision(self) -> float:
        return self.true_alerts / self.machine_alerts if self.machine_alerts else float("nan")

    @property
    def false_alerts_per_asset_day(self) -> float:
        return self.false_alerts / self.asset_days if self.asset_days else float("nan")

    @property
    def sensor_rejection_rate(self) -> float:
        return self.sensor_rejected / self.sensor_faults if self.sensor_faults else float("nan")

    @property
    def sensor_identification_rate(self) -> float:
        return self.sensor_identified / self.sensor_faults if self.sensor_faults else float("nan")


def _inside(alert: AlertRecord, episode: TruthEpisode, grace: float = 0.0) -> bool:
    return alert.asset_id == episode.asset_id and episode.start <= alert.opened_at <= episode.end + grace


def _first(alerts: list[AlertRecord], episode: TruthEpisode, kind: str, grace: float = 0.0) -> AlertRecord | None:
    hits = [a for a in alerts if a.kind == kind and _inside(a, episode, grace)]
    return min(hits, key=lambda a: a.opened_at) if hits else None


def _by_fault(episodes: list[TruthEpisode], first: dict[int, AlertRecord | None]) -> list[FaultTypeMetrics]:
    out: list[FaultTypeMetrics] = []
    for fault in sorted({e.fault for e in episodes}):
        chosen = [i for i, e in enumerate(episodes) if e.fault == fault]
        delays = [(alert.opened_at - episodes[i].start) / HOUR for i in chosen if (alert := first[i]) is not None]
        out.append(FaultTypeMetrics(fault, len(chosen), len(delays), median(delays) if delays else None))
    return out


def detection_metrics(alerts: list[AlertRecord], episodes: list[TruthEpisode], asset_days: float) -> DetectionMetrics:
    machine_alerts = [a for a in alerts if a.kind == MACHINE]
    machine = [e for e in episodes if e.category == MACHINE]
    sensor = [e for e in episodes if e.category == SENSOR]
    first = {i: _first(alerts, e, MACHINE) for i, e in enumerate(machine)}
    true_alerts = [a for a in machine_alerts if any(_inside(a, e) for e in machine)]
    false_alerts = [a for a in machine_alerts if a not in true_alerts]
    induced = [a for a in false_alerts if any(_inside(a, e, SENSOR_GRACE) for e in sensor)]
    lead = [
        (e.failure_at - alert.opened_at) / HOUR
        for i, e in enumerate(machine)
        if e.failure_at is not None and (alert := first[i]) is not None
    ]
    delay = [(hit.opened_at - e.start) / HOUR for e, hit in zip(machine, first.values(), strict=True) if hit]
    identified = [_first(alerts, e, SENSOR) for e in sensor]
    sensor_hits = [hit for e, hit in zip(sensor, identified, strict=True) if hit is not None and hit.signal == e.signal]
    typed = [
        hit
        for e, hit in zip(sensor, identified, strict=True)
        if hit is not None and hit.signal == e.signal and hit.sensor_status == e.fault
    ]
    rejected = [e for e in sensor if _first(alerts, e, MACHINE, SENSOR_GRACE) is None]
    sensor_alerts = [a for a in alerts if a.kind == SENSOR]
    false_sensor = [a for a in sensor_alerts if not any(_inside(a, e) and a.signal == e.signal for e in sensor)]
    return DetectionMetrics(
        asset_days=asset_days,
        machine_faults=len(machine),
        detected=sum(1 for hit in first.values() if hit is not None),
        machine_alerts=len(machine_alerts),
        true_alerts=len(true_alerts),
        false_alerts=len(false_alerts),
        sensor_induced_false_alerts=len(induced),
        sensor_faults=len(sensor),
        sensor_rejected=len(rejected),
        sensor_identified=len(sensor_hits),
        sensor_type_correct=len(typed),
        sensor_alerts=len(sensor_alerts),
        false_sensor_alerts=len(false_sensor),
        lead_hours=sorted(lead),
        delay_hours=sorted(delay),
        by_fault=_by_fault(machine, first),
    )
