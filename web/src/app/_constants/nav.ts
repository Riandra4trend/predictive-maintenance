import { APP_MESSAGE } from "../../messages/app/message";
import { ROUTE } from "../../shared/paths";

export const NAV_ICON = {
	GRID: "grid",
	INBOX: "inbox",
	SENSOR: "sensor",
	LIFE: "life",
	REPORT: "report",
} as const;
export type TNavIcon = (typeof NAV_ICON)[keyof typeof NAV_ICON];

export const NAV_BADGE = { ALERTS: "alerts", SENSORS: "sensors", NONE: "none" } as const;
export type TNavBadge = (typeof NAV_BADGE)[keyof typeof NAV_BADGE];

export type TNavItem = { path: string; label: string; icon: TNavIcon; end: boolean; badge: TNavBadge };

export const NAV_ITEMS: TNavItem[] = [
	{
		path: ROUTE.OVERVIEW,
		label: APP_MESSAGE.NAV_OVERVIEW,
		icon: NAV_ICON.GRID,
		end: true,
		badge: NAV_BADGE.NONE,
	},
	{
		path: ROUTE.ALERTS,
		label: APP_MESSAGE.NAV_ALERTS,
		icon: NAV_ICON.INBOX,
		end: false,
		badge: NAV_BADGE.ALERTS,
	},
	{
		path: ROUTE.SENSORS,
		label: APP_MESSAGE.NAV_SENSORS,
		icon: NAV_ICON.SENSOR,
		end: false,
		badge: NAV_BADGE.SENSORS,
	},
	{ path: ROUTE.RUL, label: APP_MESSAGE.NAV_RUL, icon: NAV_ICON.LIFE, end: false, badge: NAV_BADGE.NONE },
	{
		path: ROUTE.REPORT,
		label: APP_MESSAGE.NAV_REPORT,
		icon: NAV_ICON.REPORT,
		end: false,
		badge: NAV_BADGE.NONE,
	},
];
