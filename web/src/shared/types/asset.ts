import type { TAssetState, TExplained, TRulStatus, TSensorStatus, TSignal } from "../domain";
import type { TAlert } from "./alerts";

export type TSignalReading = {
	signal: TSignal;
	status: TSensorStatus;
	coverage: number | null;
	mean: number | null;
	contribution: number | null;
};

export type TLatestWindow = {
	start: number;
	regime: string;
	running_fraction: number | null;
	scored: boolean;
	anomaly_index: number | null;
	forest_index: number | null;
	pca_index: number | null;
	explained_by: TExplained | null;
	signals: TSignalReading[];
	ambient: number | null;
	health_index: number | null;
};

export type TBand = {
	band: number;
	name: string;
	current_share: number;
	flow_share: number;
	windows: number;
	forest_limit: number;
	pca_limit: number;
	tail_method: string;
	tail_shape: number;
	tail_peaks: number;
	vibration_baseline: number | null;
};

export type TModelCard = {
	version: number;
	trained_from: number;
	trained_to: number;
	training_windows: number;
	regime_silhouette: number;
	bands: TBand[];
	target_alerts_per_day: number;
	replayed_alerts_per_day: number;
	hi_reference: number;
	hi_sigma: number;
	rest_check: boolean;
};

export type TRulBrief = {
	status: TRulStatus;
	as_of: number;
	onset_at: number | null;
	p10: number | null;
	p50: number | null;
	p90: number | null;
	hi_now: number | null;
	limit: number;
	baseline: number;
	duty_fraction: number;
	r2: number | null;
};

export type TAssetInfo = {
	asset_id: string;
	name: string;
	area: string;
	asset_type: string;
	rated_current: number;
	rated_flow: number;
	vibration_limit: number;
	units: Record<TSignal, string>;
};

export type TAssetDetail = {
	asset: TAssetInfo;
	state: TAssetState;
	as_of: number;
	latest: TLatestWindow | null;
	model: TModelCard;
	duty_fraction_7d: number;
	alerts: TAlert[];
	rul: TRulBrief | null;
};

export type TWindowSeries = {
	asset_id: string;
	from: number;
	to: number;
	start: number[];
	regime?: string[];
	anomaly_index?: (number | null)[];
	forest_index?: (number | null)[];
	pca_index?: (number | null)[];
	health_index?: (number | null)[];
	running_fraction?: (number | null)[];
	contributions?: Record<TSignal, (number | null)[]>;
	status?: Record<TSignal, TSensorStatus[]>;
};

export type TBuckets = {
	t: number[];
	mean: (number | null)[];
	low: (number | null)[];
	high: (number | null)[];
};

export type TSignalSeries = {
	asset_id: string;
	from: number;
	to: number;
	bucket_seconds: number;
	units: Record<TSignal, string>;
	signals: Record<TSignal, TBuckets>;
	ambient: TBuckets;
};
