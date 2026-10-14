import { API_ERROR_CODE, ERROR_MESSAGE } from "../messages/errors/message";
import { LOG_EVENT, logger } from "./logger";

const REQUEST_ID_HEADER = "X-Request-ID";
const JSON_TYPE = "application/json";
const METHOD_POST = "POST";

type TErrorBody = { error?: { code?: string; request_id?: string | null; details?: unknown } };

export class EApiError extends Error {
	readonly code: string;
	readonly status: number;
	readonly requestId: string | null;
	readonly details: unknown;

	constructor(code: string, status: number, requestId: string | null, details: unknown = null) {
		super(code);
		this.code = code;
		this.status = status;
		this.requestId = requestId;
		this.details = details;
	}
}

export const errorText = (error: unknown): string => {
	const code = error instanceof EApiError ? error.code : API_ERROR_CODE.NETWORK;
	const known = ERROR_MESSAGE as Record<string, string>;
	return known[code] ?? ERROR_MESSAGE.FALLBACK;
};

export const errorReference = (error: unknown): string | null =>
	error instanceof EApiError ? error.requestId : null;

const readError = async (response: Response): Promise<EApiError> => {
	const header = response.headers.get(REQUEST_ID_HEADER);
	try {
		const body = (await response.json()) as TErrorBody;
		const code = body.error?.code ?? API_ERROR_CODE.INTERNAL;
		return new EApiError(
			code,
			response.status,
			body.error?.request_id ?? header,
			body.error?.details ?? null,
		);
	} catch {
		return new EApiError(API_ERROR_CODE.INVALID_RESPONSE, response.status, header);
	}
};

const send = async (path: string, init: RequestInit): Promise<Response> => {
	let response: Response;
	try {
		response = await fetch(path, init);
	} catch {
		logger.warn(LOG_EVENT.API_FAILED, { path, code: API_ERROR_CODE.NETWORK });
		throw new EApiError(API_ERROR_CODE.NETWORK, 0, null);
	}
	if (!response.ok) {
		const error = await readError(response);
		logger.warn(LOG_EVENT.API_FAILED, {
			path,
			status: error.status,
			code: error.code,
			request_id: error.requestId,
		});
		throw error;
	}
	return response;
};

const parse = async <T>(response: Response): Promise<T> => {
	try {
		return (await response.json()) as T;
	} catch {
		throw new EApiError(
			API_ERROR_CODE.INVALID_RESPONSE,
			response.status,
			response.headers.get(REQUEST_ID_HEADER),
		);
	}
};

export const getJson = async <T>(path: string): Promise<T> =>
	parse<T>(await send(path, { headers: { Accept: JSON_TYPE } }));

export const postJson = async <T>(path: string, body: unknown): Promise<T> =>
	parse<T>(
		await send(path, {
			method: METHOD_POST,
			headers: { Accept: JSON_TYPE, "Content-Type": JSON_TYPE },
			body: JSON.stringify(body),
		}),
	);
