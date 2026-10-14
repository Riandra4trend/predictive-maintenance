"""Follow one asset's health indicator window by window and keep its remaining-life estimate current.

Running hours accumulate from each window's running fraction, so remaining life is counted in running time. Once
the CUSUM marks an onset, the estimate is refreshed every few windows from the points since the onset; when the
indicator returns to baseline (after a repair, say) the onset clears and so does the estimate. The calendar
conversion uses the running fraction of the last seven days.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from ..config import PipelineConfig
from ..detection.model import AssetModel
from .exponential import OK, estimate_rul
from .health_index import Cusum

HEALTHY = "healthy"
DUTY_WINDOWS = 336
HISTORY_LIMIT = 4000
CONTEXT_HOURS = 48.0
HISTOGRAM_BINS = 12
ESTIMATE_MEMORY = 400


@dataclass(frozen=True)
class RulEstimate:
    as_of: float
    status: str
    limit: float
    baseline: float
    duty_fraction: float
    onset_at: float | None = None
    p10: float | None = None
    p50: float | None = None
    p90: float | None = None
    hi_now: float | None = None
    r2: float | None = None
    history: list[tuple[float, float, float]] = field(default_factory=list)
    band: list[tuple[float, float, float, float]] = field(default_factory=list)
    histogram: list[tuple[float, float, int]] = field(default_factory=list)


def _finite(value: float) -> float | None:
    return value if math.isfinite(value) else None


class RulTracker:
    def __init__(self, model: AssetModel, limit: float, config: PipelineConfig) -> None:
        self.model = model
        self.limit = limit
        self.config = config
        self.cusum = Cusum(config.cusum_drift, config.cusum_limit)
        self.running_hours = 0.0
        self.points: list[tuple[float, float, float]] = []
        self.duty: list[float] = []
        self.recent: list[float] = []
        self.since_estimate = 0
        self.latest: RulEstimate | None = None
        self.estimates: list[RulEstimate] = []

    def duty_fraction(self) -> float:
        return float(np.mean(self.duty)) if self.duty else 0.0

    def _healthy(self, at: float) -> RulEstimate:
        hi_now = self.points[-1][2] if self.points else None
        return RulEstimate(at, HEALTHY, self.limit, self.model.hi_reference, self.duty_fraction(), hi_now=hi_now)

    def step(self, at: float, running_fraction: float, hi: float) -> RulEstimate | None:
        fraction = running_fraction if math.isfinite(running_fraction) else 0.0
        self.running_hours += fraction * self.config.window_hours
        self.duty = [*self.duty[-(DUTY_WINDOWS - 1) :], fraction]
        onset = self.cusum.onset
        if math.isfinite(hi):
            self.points = [*self.points[-(HISTORY_LIMIT - 1) :], (at, self.running_hours, hi)]
            self.recent = [*self.recent[-(self.config.hi_smoothing - 1) :], hi]
            z = (float(np.median(self.recent)) - self.model.hi_reference) / self.model.hi_sigma
            onset = self.cusum.update(at, z)
        if onset is None:
            self.since_estimate = self.config.rul_every_windows
            if self.latest is None or self.latest.status != HEALTHY:
                self.latest = self._healthy(at)
            return None
        self.since_estimate += 1
        if self.since_estimate < self.config.rul_every_windows:
            return None
        self.since_estimate = 0
        self.latest = self._estimate(at, onset)
        self.estimates = [*self.estimates[-(ESTIMATE_MEMORY - 1) :], self._summary(self.latest)]
        return self.latest

    @staticmethod
    def _summary(estimate: RulEstimate) -> RulEstimate:
        return RulEstimate(
            estimate.as_of,
            estimate.status,
            estimate.limit,
            estimate.baseline,
            estimate.duty_fraction,
            estimate.onset_at,
            estimate.p10,
            estimate.p50,
            estimate.p90,
            estimate.hi_now,
            estimate.r2,
        )

    def _estimate(self, at: float, onset: float) -> RulEstimate:
        after = [(t, h, v) for t, h, v in self.points if t >= onset]
        if not after:
            return self._healthy(at)
        start_hours = after[0][1]
        hours = np.array([h - start_hours for _, h, _ in after])
        hi = np.array([v for _, _, v in after])
        fit = estimate_rul(
            hours,
            hi,
            self.model.hi_reference,
            self.limit,
            min_points=self.config.rul_min_points,
            min_r2=self.config.rul_min_r2,
            draws=self.config.rul_bootstrap,
            horizon=self.config.rul_horizon_hours,
            seed=self.config.seed,
        )
        context = [(t, h - start_hours, v) for t, h, v in self.points if t >= onset - CONTEXT_HOURS * 3600.0]
        finite = fit.samples[np.isfinite(fit.samples)]
        counts, edges = np.histogram(finite, bins=HISTOGRAM_BINS) if finite.size else (np.empty(0), np.empty(0))
        now_hours = float(hours[-1])
        return RulEstimate(
            as_of=at,
            status=fit.status,
            limit=self.limit,
            baseline=self.model.hi_reference,
            duty_fraction=self.duty_fraction(),
            onset_at=onset,
            p10=_finite(fit.p10) if fit.status == OK else None,
            p50=_finite(fit.p50) if fit.status == OK else None,
            p90=_finite(fit.p90) if fit.status == OK else None,
            hi_now=float(hi[-1]),
            r2=_finite(fit.r2),
            history=context,
            band=[
                (float(h - now_hours), float(row[0]), float(row[1]), float(row[2]))
                for h, row in zip(fit.band_hours, fit.band, strict=True)
            ],
            histogram=[(float(edges[i]), float(edges[i + 1]), int(counts[i])) for i in range(counts.size)],
        )
