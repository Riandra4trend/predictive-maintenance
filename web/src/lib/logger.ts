import { A, D } from "@mobily/ts-belt";
import { match, P } from "ts-pattern";
import { APP_VERSION } from "../shared/version";

export const LOG_LEVEL = { DEBUG: "debug", INFO: "info", WARN: "warn", ERROR: "error" } as const;
export type TLogLevel = (typeof LOG_LEVEL)[keyof typeof LOG_LEVEL];
export type TLogFields = Record<string, unknown>;

type TRedactInput = { value: unknown; sensitive: boolean };

const SERVICE = "asset-health-web";
const MASK = "***";
const BEARER_LABEL = "Bearer";
const SENSITIVE_KEY =
	/pass(word)?|secret|token|api[_-]?key|authori[sz]ation|cookie|e-?mail|phone|technician|(^|_)by$|note/i;
const EMAIL = /[\w.+-]+@[\w-]+\.[\w.-]+/g;
const PHONE = /(?:\+62|\b0)8\d{7,11}\b/g;
const BEARER = /bearer\s+[a-z0-9._~+/=-]+/gi;

const isRecord = (value: unknown): value is TLogFields => value !== null && typeof value === "object";

const scrub = (text: string): string =>
	text.replace(EMAIL, MASK).replace(PHONE, MASK).replace(BEARER, `${BEARER_LABEL} ${MASK}`);

export const redact = (value: unknown, key?: string): unknown =>
	match<TRedactInput, unknown>({ value, sensitive: key !== undefined && SENSITIVE_KEY.test(key) })
		.with({ sensitive: true }, (): unknown => MASK)
		.with({ value: P.string }, (input): unknown => scrub(input.value))
		.with({ value: P.array() }, (input): unknown =>
			A.map(input.value, (item: unknown): unknown => redact(item)),
		)
		.with({ value: P.when(isRecord) }, (input): unknown =>
			D.mapWithKey(input.value as TLogFields, (name: string, item: unknown): unknown => redact(item, name)),
		)
		.otherwise((input): unknown => input.value);

export const formatLine = (level: TLogLevel, event: string, fields: TLogFields): string =>
	JSON.stringify({
		ts: new Date().toISOString(),
		level,
		service: SERVICE,
		version: APP_VERSION,
		event,
		...(redact(fields) as TLogFields),
	});

const write = (level: TLogLevel, event: string, fields: TLogFields = {}): void => {
	const line = formatLine(level, event, fields);
	match(level)
		.with(LOG_LEVEL.ERROR, (): void => console.error(line))
		.with(LOG_LEVEL.WARN, (): void => console.warn(line))
		.with(LOG_LEVEL.DEBUG, LOG_LEVEL.INFO, (): void => console.info(line))
		.exhaustive();
};

export const logger = {
	debug: (event: string, fields?: TLogFields): void => write(LOG_LEVEL.DEBUG, event, fields),
	info: (event: string, fields?: TLogFields): void => write(LOG_LEVEL.INFO, event, fields),
	warn: (event: string, fields?: TLogFields): void => write(LOG_LEVEL.WARN, event, fields),
	error: (event: string, fields?: TLogFields): void => write(LOG_LEVEL.ERROR, event, fields),
};

export const LOG_EVENT = {
	API_FAILED: "api_request_failed",
	RENDER_FAILED: "render_failed",
	ACTION_FAILED: "alert_action_failed",
} as const;
