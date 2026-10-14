"""Algorithm settings. Defaults are the values the demo and the synthetic evaluation use."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class PipelineConfig(BaseModel):
    model_config = ConfigDict(frozen=True)

    sample_seconds: int = 60
    window_seconds: int = 1800

    min_coverage: float = 0.5
    min_signals_scored: int = 3
    spike_sigma: float = 5.0
    spike_jump_sigma: float = 3.0
    spike_memory_windows: int = 12
    spike_status_count: int = 4
    stuck_min_samples: int = 10
    flatline_share: float = 0.8

    steady_running_fraction: float = 0.95
    stopped_running_fraction: float = 0.05
    load_step_flow: float = 0.08
    load_step_current: float = 0.03
    settle_after_start: int = 4
    settle_after_step: int = 2

    regime_max_k: int = 3
    regime_min_silhouette: float = 0.5
    regime_min_share: float = 0.08
    regime_min_windows: int = 40

    folds: int = 4
    forest_trees: int = 100
    pca_variance: float = 0.95
    pot_initial_quantile: float = 0.85
    pot_run_length: int = 3
    pot_min_peaks: int = 10
    false_alerts_per_asset_day: float = 0.02

    open_after: int = 2
    clear_level: float = 0.8
    clear_after: int = 4
    alarm_level: float = 2.0
    alarm_after: int = 2
    reactivate_within_hours: float = 72.0
    instrument_hold_windows: int = 12
    sensor_open_after: int = 2
    sensor_clear_after: int = 4

    drift_horizon: int = 96
    drift_min_points: int = 24
    drift_level_sigma: float = 3.0
    drift_confirm_windows: int = 12
    drift_corroboration_sigma: float = 2.0
    shutdown_settled_windows: int = 6
    shutdown_confirm_windows: int = 2

    hi_smoothing: int = 5
    cusum_drift: float = 1.0
    cusum_limit: float = 15.0
    rul_every_windows: int = 6
    rul_min_points: int = 12
    rul_min_r2: float = 0.6
    rul_bootstrap: int = 200
    rul_alarm_hours: float = 72.0
    rul_horizon_hours: float = 5000.0

    seed: int = 7

    @property
    def slots(self) -> int:
        return self.window_seconds // self.sample_seconds

    @property
    def windows_per_day(self) -> float:
        return 86400.0 / self.window_seconds

    @property
    def window_hours(self) -> float:
        return self.window_seconds / 3600.0
