export const API_PATH = {
	HEALTH: "/health",
	PLANT: "/api/plant",
	SENSORS: "/api/sensors",
	PRECISION: "/api/feedback/precision",
	REPORT: "/api/report",
	WORK_ORDERS: "/api/work-orders.csv",
	ALERTS: "/api/alerts",
	ASSETS: "/api/assets",
} as const;

export const API_PART = {
	WINDOWS: "windows",
	SIGNALS: "signals",
	RUL: "rul",
	ACKNOWLEDGE: "acknowledge",
	RESOLVE: "resolve",
	RETRAIN: "retrain",
} as const;

export const ROUTE = {
	OVERVIEW: "/",
	ASSET: "/assets/:assetId",
	ASSETS: "/assets",
	ALERTS: "/alerts",
	SENSORS: "/sensors",
	RUL: "/remaining-life",
	REPORT: "/report",
	ANY: "*",
} as const;

export const SEARCH = {
	STATUS: "status",
	KIND: "kind",
	ALERT: "alert",
	HOURS: "hours",
	ASSET: "asset",
	FILTER: "filter",
} as const;

const segment = (value: string): string => encodeURIComponent(value);

export const apiAsset = (assetId: string, part?: string): string =>
	part ? `${API_PATH.ASSETS}/${segment(assetId)}/${part}` : `${API_PATH.ASSETS}/${segment(assetId)}`;

export const apiAlert = (alertId: string, part?: string): string =>
	part ? `${API_PATH.ALERTS}/${segment(alertId)}/${part}` : `${API_PATH.ALERTS}/${segment(alertId)}`;

export const assetRoute = (assetId: string): string => `${ROUTE.ASSETS}/${segment(assetId)}`;

export const withQuery = (path: string, query: Record<string, string>): string => {
	const params = new URLSearchParams(query).toString();
	return params ? `${path}?${params}` : path;
};
