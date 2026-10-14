import { A, D } from "@mobily/ts-belt";
import { match } from "ts-pattern";
import { ALERTS_MESSAGE, SENSOR_SYMPTOM } from "../messages/alerts/message";
import { SIGNAL_LABEL } from "../messages/domain/message";
import { ALERT_KIND, SENSOR_STATUS, type TSignal } from "../shared/domain";
import type { TAlert } from "../shared/types/alerts";

const LIST_JOIN = ", ";
const LEADING_COUNT = 2;

export const rankedSignals = (contributions: Partial<Record<TSignal, number>>): readonly TSignal[] =>
	A.sortBy(D.keys(contributions) as TSignal[], (signal: TSignal): number => -(contributions[signal] ?? 0));

export const alertTitle = (alert: TAlert): string =>
	match(alert.kind)
		.with(ALERT_KIND.MACHINE, (): string => {
			const leading = A.take(rankedSignals(alert.contributions), LEADING_COUNT);
			const names = A.map(leading, (signal: TSignal): string => SIGNAL_LABEL[signal].toLowerCase());
			return `${ALERTS_MESSAGE.MACHINE_TITLE} ${A.join(names, LIST_JOIN)}`;
		})
		.with(ALERT_KIND.SENSOR, (): string => {
			const signal = alert.signal ? SIGNAL_LABEL[alert.signal] : "";
			return `${signal} ${SENSOR_SYMPTOM[alert.sensor_status ?? SENSOR_STATUS.OK]}`;
		})
		.exhaustive();
