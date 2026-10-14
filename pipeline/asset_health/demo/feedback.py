"""Synthetic technician feedback for the demo plant, derived from the injected ground truth.

A machine alert that overlaps an injected machine fault is confirmed when the fault was repaired before the end of
the run (at the repair, with the finding a technician would write); one still developing is acknowledged and left
open. A sensor alert on a signal with an injected sensor fault is resolved as a sensor fault after its repair, or
acknowledged while it lasts. Any other alert is resolved as a false alarm after a walk-down. Alerts from the last
hours of the run are left new, as nobody would have reached them yet. Names are fictional, a first name and an initial.
"""

from __future__ import annotations

import numpy as np

from ..alerts.lifecycle import Alert, AlertKind, Verdict, Workflow, acknowledge, resolve
from .plant_adapter import TruthEpisode

HOUR = 3600.0
FRESH_HOURS = 6.0
MECHANICS = ("Rudi H.", "Sari W.", "Agus P.", "Wulan K.", "Dimas R.")
INSTRUMENT_TECHS = ("Yoga T.", "Fitri A.", "Bayu S.")
FINDINGS = {
    "bearing_wear": "Drive-end bearing outer race spalled; bearing replaced",
    "cavitation": "Suction strainer partly blocked; strainer cleaned, suction pressure restored",
    "misalignment": "Coupling misaligned after the last overhaul; realigned with a laser tool",
    "stuck": "Transmitter output frozen; module replaced",
    "flatline": "Sensor cable cut at the junction box; cable replaced",
    "drift": "Transmitter out of calibration; recalibrated against a reference",
    "spikes": "Loose terminal in the marshalling cabinet; retightened",
}
FALSE_ALARM_FINDING = "Walk-down found nothing abnormal; vibration and temperature normal on handheld check"


def _match(alert: Alert, truth: list[TruthEpisode]) -> TruthEpisode | None:
    for episode in truth:
        if episode.asset_id != alert.asset_id or not episode.start - HOUR <= alert.opened_at <= episode.end + HOUR:
            continue
        if alert.kind is AlertKind.MACHINE and episode.category == "machine":
            return episode
        if alert.kind is AlertKind.SENSOR and episode.category == "sensor" and episode.signal == alert.signal:
            return episode
    return None


def _act(alert: Alert, episode: TruthEpisode | None, now: float, end_of_run: float, rng: np.random.Generator) -> None:
    people = MECHANICS if alert.kind is AlertKind.MACHINE else INSTRUMENT_TECHS
    who = str(rng.choice(people))
    acknowledged_at = alert.opened_at + rng.uniform(0.4, 2.5) * HOUR
    if acknowledged_at < now:
        acknowledge(alert, who, acknowledged_at)
    if episode is None:
        resolved_at = alert.opened_at + rng.uniform(5.0, 20.0) * HOUR
        if resolved_at < now:
            resolve(alert, Verdict.FALSE_ALARM, who, resolved_at, FALSE_ALARM_FINDING)
        return
    repaired = episode.end < end_of_run - HOUR
    resolved_at = episode.end + rng.uniform(0.5, 2.0) * HOUR
    if repaired and resolved_at < now:
        verdict = Verdict.CONFIRMED_FAULT if alert.kind is AlertKind.MACHINE else Verdict.SENSOR_FAULT
        resolve(alert, verdict, who, resolved_at, FINDINGS.get(episode.fault))


def apply_feedback(alerts: list[Alert], truth: list[TruthEpisode], end_of_run: float, seed: int) -> int:
    rng = np.random.default_rng(seed)
    acted = 0
    for alert in sorted(alerts, key=lambda item: item.opened_at):
        if alert.workflow is not Workflow.NEW or alert.opened_at > end_of_run - FRESH_HOURS * HOUR:
            continue
        _act(alert, _match(alert, truth), end_of_run, end_of_run, rng)
        acted += alert.workflow is not Workflow.NEW
    return acted
