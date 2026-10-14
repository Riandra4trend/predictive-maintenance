import {
	ASSET_STATE,
	CONDITION,
	REGIME,
	ROUTE_TEAM,
	RUL_STATUS,
	SENSOR_STATUS,
	SEVERITY,
	SIGNAL,
	VERDICT,
	WORKFLOW,
} from "../../shared/domain";

export const STATE_LABEL = {
	[ASSET_STATE.ALARM]: "Alarm",
	[ASSET_STATE.WARNING]: "Warning",
	[ASSET_STATE.ADVISORY]: "Sensor check",
	[ASSET_STATE.HEALTHY]: "Normal",
	[ASSET_STATE.STOPPED]: "Stopped",
	[ASSET_STATE.NO_DATA]: "No data",
} as const;

export const SEVERITY_LABEL = {
	[SEVERITY.ALARM]: "Alarm",
	[SEVERITY.WARNING]: "Warning",
	[SEVERITY.ADVISORY]: "Advisory",
} as const;

export const SIGNAL_LABEL = {
	[SIGNAL.VIBRATION]: "Vibration",
	[SIGNAL.BEARING_TEMP]: "Bearing temperature",
	[SIGNAL.MOTOR_CURRENT]: "Motor current",
	[SIGNAL.DISCHARGE_PRESSURE]: "Discharge pressure",
	[SIGNAL.FLOW]: "Flow",
} as const;

export const SIGNAL_SHORT = {
	[SIGNAL.VIBRATION]: "Vib",
	[SIGNAL.BEARING_TEMP]: "Temp",
	[SIGNAL.MOTOR_CURRENT]: "Current",
	[SIGNAL.DISCHARGE_PRESSURE]: "Pressure",
	[SIGNAL.FLOW]: "Flow",
} as const;

export const UNIT_LABEL: Record<string, string> = {
	"mm/s": "mm/s",
	degC: "°C",
	A: "A",
	bar: "bar",
	Pa: "Pa",
	"m3/h": "m³/h",
	"Nm3/h": "Nm³/h",
};

export const SENSOR_STATUS_LABEL = {
	[SENSOR_STATUS.OK]: "OK",
	[SENSOR_STATUS.GAP]: "Data gap",
	[SENSOR_STATUS.SPIKES]: "Spikes",
	[SENSOR_STATUS.STUCK]: "Stuck",
	[SENSOR_STATUS.FLATLINE]: "Flatline",
	[SENSOR_STATUS.DRIFT]: "Drift",
} as const;

export const SENSOR_STATUS_HINT = {
	[SENSOR_STATUS.OK]: "Reading behaves like a live instrument",
	[SENSOR_STATUS.GAP]: "Too few samples in the window to judge",
	[SENSOR_STATUS.SPIKES]: "Isolated impossible samples, removed before scoring",
	[SENSOR_STATUS.STUCK]: "Same exact value while the machine runs; masked from scoring",
	[SENSOR_STATUS.FLATLINE]: "Pinned to a range limit; masked from scoring",
	[SENSOR_STATUS.DRIFT]: "Moving away from what the other signals imply; masked from scoring",
} as const;

export const REGIME_LABEL: Record<string, string> = {
	[REGIME.STOPPED]: "Stopped",
	[REGIME.TRANSIENT]: "Start or load change",
	[REGIME.SETTLING]: "Settling",
	[REGIME.NOVEL]: "Unlearned load",
	[REGIME.LOW_COVERAGE]: "Low coverage",
	[REGIME.BAND_1]: "Low load",
	[REGIME.BAND_2]: "Mid load",
	[REGIME.BAND_3]: "High load",
};

export const REGIME_SHORT_LABEL: Record<string, string> = {
	...REGIME_LABEL,
	[REGIME.TRANSIENT]: "Load change",
	[REGIME.NOVEL]: "New load",
	[REGIME.LOW_COVERAGE]: "Low data",
};

export const VERDICT_LABEL = {
	[VERDICT.CONFIRMED_FAULT]: "Confirmed fault",
	[VERDICT.FALSE_ALARM]: "False alarm",
	[VERDICT.SENSOR_FAULT]: "Sensor fault",
} as const;

export const WORKFLOW_LABEL = {
	[WORKFLOW.NEW]: "New",
	[WORKFLOW.ACKNOWLEDGED]: "Acknowledged",
	[WORKFLOW.RESOLVED]: "Resolved",
} as const;

export const CONDITION_LABEL = {
	[CONDITION.ACTIVE]: "Active",
	[CONDITION.CLEARED]: "Back to normal",
} as const;

export const TEAM_LABEL = {
	[ROUTE_TEAM.RELIABILITY]: "Reliability",
	[ROUTE_TEAM.INSTRUMENTATION]: "Instrumentation",
} as const;

export const RUL_STATUS_LABEL = {
	[RUL_STATUS.OK]: "Estimate available",
	[RUL_STATUS.HEALTHY]: "No degradation trend",
	[RUL_STATUS.POOR_FIT]: "Trend too irregular to extrapolate",
	[RUL_STATUS.NO_TREND]: "No rising trend",
	[RUL_STATUS.INSUFFICIENT]: "Trend too short so far",
	[RUL_STATUS.BEYOND]: "Beyond the planning horizon",
	[RUL_STATUS.UNAVAILABLE]: "Not computed",
} as const;

export const ASSET_TYPE_LABEL: Record<string, string> = {
	pump: "Centrifugal pump",
	compressor: "Screw compressor",
	fan: "Fan",
};

export const FAULT_LABEL: Record<string, string> = {
	bearing_wear: "Bearing wear",
	cavitation: "Cavitation",
	misalignment: "Misalignment",
};
