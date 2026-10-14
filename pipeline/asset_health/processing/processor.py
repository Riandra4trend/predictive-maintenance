"""Process windows for one asset: sensor health, features, regimes, scores, alerts and remaining life.

The batch path hands over a grid of many windows and the streaming path one window at a time; the stateless steps
work row by row and the stateful ones walk the windows in order from the same carried state, so both paths give
the same results. The processor is pickled between runs, which keeps that state across restarts.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..alerts.engine import MachineAlertEngine
from ..alerts.lifecycle import Alert
from ..alerts.sensor_engine import SensorAlertEngine
from ..arrays import BoolArray, FloatArray, Int8Array, IntArray
from ..config import PipelineConfig
from ..contracts import SIGNAL_INDEX, AssetProfile, Signal
from ..detection.model import AssetModel
from ..detection.scoring import score_windows
from ..features.extract import FEATURES, extract
from ..features.grid import WindowGrid
from ..quality.drift import DriftDetector
from ..quality.rules import assess
from ..rul.health_index import health_index
from ..rul.tracker import RulEstimate, RulTracker
from .sequence import Sequencer, SequenceState

VIB = SIGNAL_INDEX[Signal.VIBRATION]
CURRENT = SIGNAL_INDEX[Signal.MOTOR_CURRENT]
RISE = FEATURES.index("bearing_temp.rise")
CURRENT_MEAN = FEATURES.index("motor_current.mean")


@dataclass(frozen=True)
class WindowResults:
    asset_id: str
    model_version: int
    starts: FloatArray
    regime: IntArray
    running_fraction: FloatArray
    scored: BoolArray
    forest_index: FloatArray
    pca_index: FloatArray
    anomaly_index: FloatArray
    explained_by: Int8Array
    contributions: FloatArray
    status: Int8Array
    coverage: FloatArray
    means: FloatArray
    ambient: FloatArray
    temp_rise: FloatArray
    hi: FloatArray
    features: FloatArray

    @property
    def n(self) -> int:
        return int(self.starts.shape[0])


class AssetProcessor:
    def __init__(self, profile: AssetProfile, model: AssetModel, config: PipelineConfig) -> None:
        self.profile = profile
        self.model = model
        self.config = config
        drift = DriftDetector(model.redundancy, model.rest, config)
        self.sequencer = Sequencer(profile, config, model.regimes, drift)
        self.sequence_state = SequenceState()
        self.machine = MachineAlertEngine(profile.asset_id, config, model.version)
        self.sensors = SensorAlertEngine(profile.asset_id, config, model.version)
        self.rul = RulTracker(model, profile.vib_limit, config)
        self.processed_until: float | None = None

    def adopt(self, model: AssetModel) -> None:
        """Swap in a retrained model; carried state (statuses, alerts, health history) is kept."""
        self.model = model
        self.sequencer = Sequencer(
            self.profile, self.config, model.regimes, DriftDetector(model.redundancy, model.rest, self.config)
        )
        self.machine.model_version = model.version
        self.sensors.model_version = model.version
        self.rul.model = model

    @property
    def alerts(self) -> list[Alert]:
        return [*self.machine.alerts, *self.sensors.alerts]

    @property
    def rul_estimate(self) -> RulEstimate | None:
        return self.rul.latest

    def process(self, grid: WindowGrid) -> WindowResults:
        config, model = self.config, self.model
        quality = assess(grid, self.profile, config)
        features = extract(quality, grid, self.profile, config.load_step_flow, config.load_step_current)
        sequence = self.sequencer.run(quality, features, self.sequence_state)
        scores = score_windows(model, features.features, sequence.regime, sequence.masked)
        current = np.where(sequence.masked[:, CURRENT], np.nan, features.features[:, CURRENT_MEAN])
        hi = health_index(features.means[:, VIB], current, sequence.regime, model)
        hi[sequence.masked[:, VIB]] = np.nan
        for w in range(grid.n_windows):
            at = float(grid.starts[w])
            self.machine.step(
                at,
                bool(sequence.scored[w]),
                float(scores.anomaly_index[w]),
                scores.contributions[w],
                int(sequence.regime[w]),
                sequence.suspect[w],
            )
            self.sensors.step(at, sequence.status[w])
            estimate = self.rul.step(at, float(quality.running_fraction[w]), float(hi[w]))
            if estimate is not None:
                self.machine.note_rul(at, estimate.p10)
        if grid.n_windows:
            self.processed_until = float(grid.starts[-1]) + config.window_seconds
        return WindowResults(
            asset_id=self.profile.asset_id,
            model_version=model.version,
            starts=grid.starts,
            regime=sequence.regime,
            running_fraction=quality.running_fraction,
            scored=sequence.scored,
            forest_index=scores.forest_index,
            pca_index=scores.pca_index,
            anomaly_index=scores.anomaly_index,
            explained_by=scores.explained_by,
            contributions=scores.contributions,
            status=sequence.status,
            coverage=quality.coverage,
            means=features.means,
            ambient=features.ambient,
            temp_rise=features.features[:, RISE],
            hi=hi,
            features=features.features,
        )
