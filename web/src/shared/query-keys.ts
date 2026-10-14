export const QUERY_ROOT = {
	HEALTH: "health",
	PLANT: "plant",
	ASSET: "asset",
	WINDOWS: "windows",
	SIGNALS: "signals",
	RUL: "rul",
	ALERTS: "alerts",
	ALERT: "alert",
	PRECISION: "precision",
	SENSORS: "sensors",
	REPORT: "report",
} as const;

export const queryKey = {
	health: (): string[] => [QUERY_ROOT.HEALTH],
	plant: (): string[] => [QUERY_ROOT.PLANT],
	asset: (assetId: string): string[] => [QUERY_ROOT.ASSET, assetId],
	windows: (assetId: string, hours: number): (string | number)[] => [QUERY_ROOT.WINDOWS, assetId, hours],
	signals: (assetId: string, hours: number): (string | number)[] => [QUERY_ROOT.SIGNALS, assetId, hours],
	rul: (assetId: string): string[] => [QUERY_ROOT.RUL, assetId],
	alerts: (status: string, kind: string): string[] => [QUERY_ROOT.ALERTS, status, kind],
	alert: (alertId: string): string[] => [QUERY_ROOT.ALERT, alertId],
	precision: (): string[] => [QUERY_ROOT.PRECISION],
	sensors: (): string[] => [QUERY_ROOT.SENSORS],
	report: (): string[] => [QUERY_ROOT.REPORT],
};
