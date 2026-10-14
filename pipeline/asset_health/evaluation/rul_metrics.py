"""Remaining-life metrics on run-to-failure trajectories.

Each estimate is compared with the true running hours left at the moment it was made. RMSE and MAE use the median
estimate; coverage is how often the truth lies inside the 10 to 90 percent range. The prognostic horizon of one
trajectory follows Saxena and others' definition: the true remaining life at the first estimate from which every
later median estimate stays within plus or minus ``alpha`` times the trajectory's total life of the truth, or zero
when that never happens.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

ALPHA = 0.1
LIFE_BUCKETS = ((0.0, 0.5), (0.5, 0.75), (0.75, 1.0))


@dataclass(frozen=True)
class RulPoint:
    trajectory: str
    true_rul: float
    life: float
    p10: float
    p50: float
    p90: float

    @property
    def life_used(self) -> float:
        return 1.0 - self.true_rul / self.life


@dataclass(frozen=True)
class RulMetrics:
    trajectories: int
    with_estimate: int
    estimates: int
    rmse_hours: float
    mae_hours: float
    coverage: float
    mean_horizon_hours: float
    mean_horizon_share: float
    rmse_by_life_used: list[tuple[float, float, float, int]]


def prognostic_horizon(points: list[RulPoint], alpha: float = ALPHA) -> float:
    ordered = sorted(points, key=lambda point: -point.true_rul)
    inside = [abs(point.p50 - point.true_rul) <= alpha * point.life for point in ordered]
    for index in range(len(ordered)):
        if all(inside[index:]):
            return ordered[index].true_rul
    return 0.0


def _rmse(errors: list[float]) -> float:
    return float(math.sqrt(np.mean(np.square(errors)))) if errors else float("nan")


def rul_metrics(points: list[RulPoint], trajectories: int, lives: dict[str, float]) -> RulMetrics:
    errors = [point.p50 - point.true_rul for point in points]
    covered = [point.p10 <= point.true_rul <= point.p90 for point in points]
    grouped: dict[str, list[RulPoint]] = {}
    for point in points:
        grouped.setdefault(point.trajectory, []).append(point)
    horizons = {name: prognostic_horizon(group) for name, group in grouped.items()}
    buckets = []
    for low, high in LIFE_BUCKETS:
        chosen = [p.p50 - p.true_rul for p in points if low <= p.life_used < high]
        buckets.append((low, high, _rmse(chosen), len(chosen)))
    shares = [horizons.get(name, 0.0) / life for name, life in lives.items()]
    return RulMetrics(
        trajectories=trajectories,
        with_estimate=len(grouped),
        estimates=len(points),
        rmse_hours=_rmse(errors),
        mae_hours=float(np.mean(np.abs(errors))) if errors else float("nan"),
        coverage=float(np.mean(covered)) if covered else float("nan"),
        mean_horizon_hours=float(np.mean([horizons.get(name, 0.0) for name in lives])) if lives else float("nan"),
        mean_horizon_share=float(np.mean(shares)) if shares else float("nan"),
        rmse_by_life_used=buckets,
    )
