import type { TAlertKind, TAssetState, TSensorStatus, TSeverity, TSignal, TWorkflow } from "../domain";

export type TSite = { id: string | null; name: string | null; time_zone: string | null; synthetic: boolean };

export type TRulSummary = {
	p10: number | null;
	p50: number | null;
	p90: number | null;
	duty_fraction: number | null;
	hi_now: number | null;
	limit: number | null;
};

export type TOpenAlertRef = { alert_id: string; severity: TSeverity; kind: TAlertKind; workflow: TWorkflow };

export type TSensorIssue = { signal: TSignal; status: TSensorStatus };

export type TAssetTile = {
	asset_id: string;
	name: string;
	area: string;
	asset_type: string;
	state: TAssetState;
	regime: string | null;
	anomaly_index: number | null;
	top_signal: TSignal | null;
	trend: (number | null)[];
	rul: TRulSummary | null;
	model_version: number;
	open_alert: TOpenAlertRef | null;
	sensor_issues: TSensorIssue[];
	signals_usable: number;
};

export type TKpis = Record<TAssetState, number> & {
	assets: number;
	open_machine_alerts: number;
	open_sensor_alerts: number;
	estimates: number;
};

export type TArea = { name: string; assets: TAssetTile[] };

export type TPlantOverview = {
	site: TSite;
	as_of: number;
	trend_start: number;
	window_minutes: number;
	kpis: TKpis;
	areas: TArea[];
};

export type THealth = { status: string; service: string; version: string; warehouse: string; as_of?: number };
