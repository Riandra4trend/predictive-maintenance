export const ASSET_STATE = {
	ALARM: "alarm",
	WARNING: "warning",
	ADVISORY: "advisory",
	HEALTHY: "healthy",
	STOPPED: "stopped",
	NO_DATA: "no_data",
} as const;
export type TAssetState = (typeof ASSET_STATE)[keyof typeof ASSET_STATE];
export const STATE_ORDER: TAssetState[] = [
	ASSET_STATE.ALARM,
	ASSET_STATE.WARNING,
	ASSET_STATE.ADVISORY,
	ASSET_STATE.HEALTHY,
	ASSET_STATE.STOPPED,
	ASSET_STATE.NO_DATA,
];

export const SEVERITY = { ALARM: "alarm", WARNING: "warning", ADVISORY: "advisory" } as const;
export type TSeverity = (typeof SEVERITY)[keyof typeof SEVERITY];

export const ALERT_KIND = { MACHINE: "machine", SENSOR: "sensor" } as const;
export type TAlertKind = (typeof ALERT_KIND)[keyof typeof ALERT_KIND];

export const WORKFLOW = { NEW: "new", ACKNOWLEDGED: "acknowledged", RESOLVED: "resolved" } as const;
export type TWorkflow = (typeof WORKFLOW)[keyof typeof WORKFLOW];

export const CONDITION = { ACTIVE: "active", CLEARED: "cleared" } as const;
export type TCondition = (typeof CONDITION)[keyof typeof CONDITION];

export const VERDICT = {
	CONFIRMED_FAULT: "confirmed_fault",
	FALSE_ALARM: "false_alarm",
	SENSOR_FAULT: "sensor_fault",
} as const;
export type TVerdict = (typeof VERDICT)[keyof typeof VERDICT];
export const MACHINE_VERDICTS: TVerdict[] = [
	VERDICT.CONFIRMED_FAULT,
	VERDICT.FALSE_ALARM,
	VERDICT.SENSOR_FAULT,
];
export const SENSOR_VERDICTS: TVerdict[] = [VERDICT.SENSOR_FAULT, VERDICT.FALSE_ALARM];

export const SENSOR_STATUS = {
	OK: "ok",
	GAP: "gap",
	SPIKES: "spikes",
	STUCK: "stuck",
	FLATLINE: "flatline",
	DRIFT: "drift",
} as const;
export type TSensorStatus = (typeof SENSOR_STATUS)[keyof typeof SENSOR_STATUS];

export const SIGNAL = {
	VIBRATION: "vibration_rms",
	BEARING_TEMP: "bearing_temp",
	MOTOR_CURRENT: "motor_current",
	DISCHARGE_PRESSURE: "discharge_pressure",
	FLOW: "flow",
} as const;
export type TSignal = (typeof SIGNAL)[keyof typeof SIGNAL];
export const SIGNALS: TSignal[] = [
	SIGNAL.VIBRATION,
	SIGNAL.BEARING_TEMP,
	SIGNAL.MOTOR_CURRENT,
	SIGNAL.DISCHARGE_PRESSURE,
	SIGNAL.FLOW,
];

export const REGIME = {
	STOPPED: "stopped",
	TRANSIENT: "transient",
	SETTLING: "settling",
	NOVEL: "novel",
	LOW_COVERAGE: "low_coverage",
	BAND_1: "band_1",
	BAND_2: "band_2",
	BAND_3: "band_3",
} as const;
export type TRegime = (typeof REGIME)[keyof typeof REGIME];

export const RUL_STATUS = {
	OK: "ok",
	HEALTHY: "healthy",
	POOR_FIT: "poor_fit",
	NO_TREND: "no_trend",
	INSUFFICIENT: "insufficient_data",
	BEYOND: "beyond_horizon",
	UNAVAILABLE: "unavailable",
} as const;
export type TRulStatus = (typeof RUL_STATUS)[keyof typeof RUL_STATUS];

export const ROUTE_TEAM = { RELIABILITY: "reliability", INSTRUMENTATION: "instrumentation" } as const;
export type TRouteTeam = (typeof ROUTE_TEAM)[keyof typeof ROUTE_TEAM];

export const EXPLAINED = { LEVEL: "level", RELATIONSHIP: "relationship" } as const;
export type TExplained = (typeof EXPLAINED)[keyof typeof EXPLAINED];

export const ALERT_STATUS_FILTER = {
	ACTIVE: "active",
	NEW: "new",
	ACKNOWLEDGED: "acknowledged",
	RESOLVED: "resolved",
	ALL: "all",
} as const;
export type TAlertStatusFilter = (typeof ALERT_STATUS_FILTER)[keyof typeof ALERT_STATUS_FILTER];

export const ALERT_KIND_FILTER = { ALL: "all", MACHINE: "machine", SENSOR: "sensor" } as const;
export type TAlertKindFilter = (typeof ALERT_KIND_FILTER)[keyof typeof ALERT_KIND_FILTER];

export const RANGE_HOURS = { DAY: 24, THREE_DAYS: 72, WEEK: 168, FOUR_WEEKS: 672 } as const;
export type TRangeHours = (typeof RANGE_HOURS)[keyof typeof RANGE_HOURS];

export const STATE_FILTER = {
	ALL: "all",
	ATTENTION: "attention",
	SENSORS: "sensors",
	STOPPED: "stopped",
} as const;
export type TStateFilter = (typeof STATE_FILTER)[keyof typeof STATE_FILTER];

export const ALERT_LIMIT = 1;
export const CLEAR_LEVEL = 0.8;
