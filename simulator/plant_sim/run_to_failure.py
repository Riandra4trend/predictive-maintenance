"""Run-to-failure trajectories for remaining-useful-life evaluation.

Each trajectory is a single asset on continuous duty, healthy for a few days, then wearing a bearing until its
vibration at the reference load reaches the limit. Life after onset and the curvature of the exponential vary per
trajectory, and load changes, trips, noise and gaps stay on, so the estimator sees realistic data.
"""

from __future__ import annotations

from .catalogue import AssetType, Duty, demo_catalogue
from .clock import rng_for
from .machine_faults import MachineFaultSpec
from .scenario import DEMO_START, Scenario
from .truth import MachineFault

HEALTHY_DAYS = 7.0
TEMPLATES = ("P-101A", "P-201A", "K-301A", "F-401A", "F-110A")


def run_to_failure_scenarios(count: int, seed: int) -> list[Scenario]:
    by_id = {spec.asset_id: spec for spec in demo_catalogue()}
    scenarios: list[Scenario] = []
    for index in range(count):
        rng = rng_for(seed, "rtf", str(index))
        template = by_id[TEMPLATES[index % len(TEMPLATES)]]
        duty = Duty.VFD_LOAD if template.asset_type is AssetType.FAN else Duty.CONTINUOUS
        asset_id = f"RTF-{index + 1:02d}"
        spec = template.model_copy(
            update={"asset_id": asset_id, "name": f"Run-to-failure unit {index + 1}", "duty": duty, "staged": False}
        )
        life = float(rng.uniform(140.0, 420.0))
        days = HEALTHY_DAYS + life / 24.0 / 0.93 + 1.5
        scenarios.append(
            Scenario(
                name=f"rtf-{index + 1:02d}",
                seed=seed * 1000 + index,
                start=DEMO_START,
                days=days,
                training_days=HEALTHY_DAYS - 1.0,
                catalogue=[spec],
                machine_faults=[
                    MachineFaultSpec(
                        asset_id=asset_id,
                        fault=MachineFault.BEARING_WEAR,
                        start_day=HEALTHY_DAYS,
                        life_hours=life,
                        curvature=float(rng.uniform(2.0, 4.0)),
                    )
                ],
            )
        )
    return scenarios
