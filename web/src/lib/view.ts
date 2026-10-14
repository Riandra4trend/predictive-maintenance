import type { UseQueryResult } from "@tanstack/react-query";
import { match } from "ts-pattern";

export const VIEW = { LOADING: "loading", ERROR: "error", READY: "ready" } as const;

export const QUERY_STATUS = { PENDING: "pending", ERROR: "error", SUCCESS: "success" } as const;

export type TLoadingView = { kind: typeof VIEW.LOADING };
export type TErrorView = { kind: typeof VIEW.ERROR; error: unknown; retry: () => void };
export type TReadyView<T> = { kind: typeof VIEW.READY; data: T };
export type TView<T> = TLoadingView | TErrorView | TReadyView<T>;

export const toView = <T>(query: UseQueryResult<T>): TView<T> =>
	match(query)
		.with({ status: QUERY_STATUS.PENDING }, (): TView<T> => ({ kind: VIEW.LOADING }))
		.with(
			{ status: QUERY_STATUS.ERROR },
			(failed): TView<T> => ({
				kind: VIEW.ERROR,
				error: failed.error,
				retry: (): void => void failed.refetch(),
			}),
		)
		.with({ status: QUERY_STATUS.SUCCESS }, (loaded): TView<T> => ({ kind: VIEW.READY, data: loaded.data }))
		.exhaustive();

export const mapView = <T, U>(view: TView<T>, project: (data: T) => U): TView<U> =>
	match(view)
		.with({ kind: VIEW.READY }, (ready): TView<U> => ({ kind: VIEW.READY, data: project(ready.data) }))
		.with({ kind: VIEW.LOADING }, (loading): TView<U> => loading)
		.with({ kind: VIEW.ERROR }, (failed): TView<U> => failed)
		.exhaustive();
