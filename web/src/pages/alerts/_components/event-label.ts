import { match } from "ts-pattern";
import { ALERTS_MESSAGE } from "../../../messages/alerts/message";
import { FORMAT_MESSAGE } from "../../../messages/format/message";
import type { TAlertEvent } from "../../../shared/types/alerts";

export const ALERT_EVENT = {
	OPENED: "opened",
	ESCALATED: "escalated",
	CLEARED: "cleared",
	REACTIVATED: "reactivated",
	ACKNOWLEDGED: "acknowledged",
	RESOLVED: "resolved",
} as const;

export const ESCALATION = { RUL: "rul", INDEX: "index" } as const;

const escalation = (detail: string): string =>
	match(detail)
		.with(ESCALATION.RUL, (): string => ALERTS_MESSAGE.ESCALATED_RUL)
		.otherwise((): string => ALERTS_MESSAGE.ESCALATED_INDEX);

export const eventLabel = (event: TAlertEvent): string =>
	match(event.event)
		.with(ALERT_EVENT.OPENED, (): string => ALERTS_MESSAGE.EVENT_OPENED)
		.with(
			ALERT_EVENT.ESCALATED,
			(): string => `${ALERTS_MESSAGE.EVENT_ESCALATED}${FORMAT_MESSAGE.SEPARATOR}${escalation(event.detail)}`,
		)
		.with(ALERT_EVENT.CLEARED, (): string => ALERTS_MESSAGE.EVENT_CLEARED)
		.with(ALERT_EVENT.REACTIVATED, (): string => ALERTS_MESSAGE.EVENT_REACTIVATED)
		.with(ALERT_EVENT.ACKNOWLEDGED, (): string => ALERTS_MESSAGE.EVENT_ACKNOWLEDGED)
		.with(ALERT_EVENT.RESOLVED, (): string => ALERTS_MESSAGE.EVENT_RESOLVED)
		.otherwise((): string => event.event);
