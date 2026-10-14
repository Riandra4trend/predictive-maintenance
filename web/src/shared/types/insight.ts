import type { TRulStatus, TSensorStatus, TSignal } from "../domain";
import type { TAlert } from "./alerts";

export type TRulHistoryPoint = [number, number, number];
export type TRulBandPoint = [number, number, number, number];
export type TRulHistogramBin = [number, number, number];

export type TRulDetail = {
	asset_id: string;
	name: string;
	status: TRulStatus;
	unit?: string;
	as_of?: number;
	limit?: number;
	baseline?: number;
	duty_fraction?: number;
	onset_at?: number | null;
	p10?: number | null;
	p50?: number | null;
	p90?: number | null;
	hi_now?: number | null;
	r2?: number | null;
	history?: TRulHistoryPoint[];
	band?: TRulBandPoint[];
	histogram?: TRulHistogramBin[];
	trend?: { as_of: number; p10: number | null; p50: number | null; p90: number | null }[];
};

export type TSensorCell = { signal: TSignal; status: TSensorStatus; coverage: number | null };

export type TSensorRow = { asset_id: string; name: string; area: string; cells: TSensorCell[] };

export type TSensorMatrix = { as_of: number; signals: TSignal[]; assets: TSensorRow[]; alerts: TAlert[] };

export type TFaultMetric = {
	fault: string;
	injected: number;
	detected: number;
	median_delay_hours: number | null;
};

export type TDetectionMetrics = {
	plants: number;
	assets: number;
	asset_days: number;
	machine_faults: number;
	detected: number;
	recall: number | null;
	machine_alerts: number;
	true_alerts: number;
	false_alerts: number;
	precision: number | null;
	false_alerts_per_asset_day: number | null;
	sensor_induced_false_alerts: number;
	median_delay_hours: number | null;
	median_lead_hours_before_limit: number | null;
	bearing_faults_with_lead_time: number;
	sensor_faults: number;
	sensor_rejected: number;
	sensor_rejection_rate: number | null;
	sensor_identified: number;
	sensor_identification_rate: number | null;
	sensor_type_correct: number;
	false_sensor_alerts: number;
	calibration_replay_alerts_per_day: number | null;
	by_fault: TFaultMetric[];
};

export type TLifeBucket = { from: number; to: number; rmse_hours: number | null; estimates: number };

export type TRulMetrics = {
	trajectories: number;
	with_estimate: number;
	estimates: number;
	rmse_hours: number | null;
	mae_hours: number | null;
	p10_p90_coverage: number | null;
	mean_prognostic_horizon_hours: number | null;
	mean_prognostic_horizon_share_of_life: number | null;
	rmse_by_life_used: TLifeBucket[];
};

export type TReport = {
	label: string;
	version: string;
	generated_at: string;
	conditions: Record<string, string | number | number[]>;
	detection: TDetectionMetrics;
	remaining_life: TRulMetrics;
};
