import { match, P } from "ts-pattern";
import { UNIT_LABEL } from "../messages/domain/message";
import { FORMAT_MESSAGE } from "../messages/format/message";

const LOCALE = "en-GB";
const NUMBER_LOCALE = "en-US";
const ZONE = "Asia/Jakarta";
const HOUR_MS = 3_600_000;
const DAY_HOURS = 24;
const LONG_HOURS = 72;

export const DATE_STYLE = { DATETIME: "datetime", TIME: "time", DATE: "date", DAY_TIME: "day_time" } as const;
export type TDateStyle = (typeof DATE_STYLE)[keyof typeof DATE_STYLE];

const FORMATTERS: Record<TDateStyle, Intl.DateTimeFormat> = {
	[DATE_STYLE.DATETIME]: new Intl.DateTimeFormat(LOCALE, {
		timeZone: ZONE,
		day: "2-digit",
		month: "short",
		hour: "2-digit",
		minute: "2-digit",
		hourCycle: "h23",
	}),
	[DATE_STYLE.TIME]: new Intl.DateTimeFormat(LOCALE, {
		timeZone: ZONE,
		hour: "2-digit",
		minute: "2-digit",
		hourCycle: "h23",
	}),
	[DATE_STYLE.DATE]: new Intl.DateTimeFormat(LOCALE, { timeZone: ZONE, day: "2-digit", month: "short" }),
	[DATE_STYLE.DAY_TIME]: new Intl.DateTimeFormat(LOCALE, {
		timeZone: ZONE,
		weekday: "short",
		day: "2-digit",
		month: "short",
		year: "numeric",
		hour: "2-digit",
		minute: "2-digit",
		hourCycle: "h23",
	}),
};

const grouped = (digits: number): Intl.NumberFormat =>
	new Intl.NumberFormat(NUMBER_LOCALE, { minimumFractionDigits: digits, maximumFractionDigits: digits });

export const isNumber = (value: number | null | undefined): value is number =>
	typeof value === "number" && Number.isFinite(value);

export const formatWib = (epochMs: number, style: TDateStyle = DATE_STYLE.DATETIME): string =>
	FORMATTERS[style].format(new Date(epochMs)).replace(",", "");

export const formatNumber = (value: number | null | undefined, digits = 1): string =>
	isNumber(value) ? grouped(digits).format(value) : FORMAT_MESSAGE.DASH;

export const formatIndex = (value: number | null | undefined): string =>
	match(value)
		.with(
			P.when((v: number | null | undefined): boolean => !isNumber(v)),
			(): string => FORMAT_MESSAGE.DASH,
		)
		.with(
			P.when((v: number | null | undefined): boolean => (v ?? 0) >= 10),
			(): string => formatNumber(value, 0),
		)
		.otherwise((): string => formatNumber(value, 2));

export const formatPercent = (share: number | null | undefined, digits = 0): string =>
	isNumber(share) ? `${grouped(digits).format(share * 100)}${FORMAT_MESSAGE.PERCENT}` : FORMAT_MESSAGE.DASH;

export const formatHours = (hours: number | null | undefined): string =>
	match(hours)
		.with(
			P.when((v: number | null | undefined): boolean => !isNumber(v)),
			(): string => FORMAT_MESSAGE.DASH,
		)
		.with(
			P.when((v: number | null | undefined): boolean => (v ?? 0) > LONG_HOURS),
			(): string => `${formatNumber((hours ?? 0) / DAY_HOURS, 1)} ${FORMAT_MESSAGE.DAYS}`,
		)
		.otherwise((): string => `${formatNumber(hours, 0)} ${FORMAT_MESSAGE.HOURS}`);

export const formatRange = (low: number | null | undefined, high: number | null | undefined): string =>
	`${formatNumber(low, 0)} ${FORMAT_MESSAGE.TO} ${formatNumber(high, 0)}`;

export const formatAgo = (epochMs: number, nowMs: number): string => {
	const hours = Math.max(0, (nowMs - epochMs) / HOUR_MS);
	return match(hours)
		.with(
			P.when((h: number): boolean => h < 1),
			(): string => `${Math.round(hours * 60)} ${FORMAT_MESSAGE.MINUTES} ${FORMAT_MESSAGE.AGO}`,
		)
		.with(
			P.when((h: number): boolean => h < DAY_HOURS * 2),
			(): string => `${Math.round(hours)} ${FORMAT_MESSAGE.HOURS} ${FORMAT_MESSAGE.AGO}`,
		)
		.otherwise((): string => `${Math.round(hours / DAY_HOURS)} ${FORMAT_MESSAGE.DAYS} ${FORMAT_MESSAGE.AGO}`);
};

export const unitLabel = (unit: string | undefined): string => (unit ? (UNIT_LABEL[unit] ?? unit) : "");

export const formatReading = (value: number | null | undefined, unit: string | undefined): string => {
	const digits = match(value)
		.with(
			P.when((v: number | null | undefined): boolean => Math.abs(v ?? 0) >= 1000),
			(): number => 0,
		)
		.with(
			P.when((v: number | null | undefined): boolean => Math.abs(v ?? 0) >= 100),
			(): number => 1,
		)
		.otherwise((): number => 2);
	return isNumber(value) ? `${formatNumber(value, digits)} ${unitLabel(unit)}` : FORMAT_MESSAGE.DASH;
};
