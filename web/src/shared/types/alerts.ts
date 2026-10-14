import type {
	TAlertKind,
	TCondition,
	TRouteTeam,
	TSensorStatus,
	TSeverity,
	TSignal,
	TVerdict,
	TWorkflow,
} from "../domain";

export type TAlertEvent = { at: number; event: string; severity: TSeverity; detail: string };

export type TAlert = {
	alert_id: string;
	asset_id: string;
	kind: TAlertKind;
	route: TRouteTeam;
	severity: TSeverity;
	condition: TCondition;
	workflow: TWorkflow;
	signal: TSignal | null;
	sensor_status: TSensorStatus | null;
	opened_at: number;
	last_active_at: number;
	cleared_at: number | null;
	acknowledged_at: number | null;
	acknowledged_by: string | null;
	resolved_at: number | null;
	resolved_by: string | null;
	verdict: TVerdict | null;
	finding: string | null;
	note: string | null;
	peak_index: number;
	window_count: number;
	regime_at_open: number;
	contributions: Partial<Record<TSignal, number>>;
	model_version: number;
	rul_p10_hours: number | null;
	events?: TAlertEvent[];
};

export type TAlertList = { items: TAlert[]; count: number };

export type TPrecisionWeek = {
	week_start: number;
	confirmed: number;
	false_alarm: number;
	sensor_fault: number;
	unresolved: number;
	precision: number | null;
	cumulative_precision: number | null;
};

export type TPrecisionModel = {
	model_version: number;
	confirmed: number;
	false_alarm: number;
	sensor_fault: number;
	unresolved: number;
	precision: number | null;
};

export type TPrecision = {
	weeks: TPrecisionWeek[];
	models: TPrecisionModel[];
	resolved: number;
	total: number;
};

export type TAcknowledgeInput = { by: string };

export type TResolveInput = { by: string; verdict: TVerdict; finding: string | null; note: string | null };
