import { A } from "@mobily/ts-belt";
import { type UseMutationResult, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useSearchParams } from "react-router-dom";
import { getJson, postJson } from "../../../lib/api-client";
import { type TView, toView } from "../../../lib/view";
import {
	ALERT_KIND_FILTER,
	ALERT_STATUS_FILTER,
	type TAlertKindFilter,
	type TAlertStatusFilter,
} from "../../../shared/domain";
import { API_PART, API_PATH, apiAlert, SEARCH, withQuery } from "../../../shared/paths";
import { QUERY_ROOT, queryKey } from "../../../shared/query-keys";
import type {
	TAcknowledgeInput,
	TAlert,
	TAlertList,
	TPrecision,
	TResolveInput,
} from "../../../shared/types/alerts";

export type TAlertsScreen = {
	status: TAlertStatusFilter;
	kind: TAlertKindFilter;
	selectedId: string | null;
	setStatus: (status: TAlertStatusFilter) => void;
	setKind: (kind: TAlertKindFilter) => void;
	select: (alertId: string) => void;
	list: TView<TAlertList>;
	detail: TView<TAlert> | null;
	precision: TView<TPrecision>;
	acknowledge: UseMutationResult<TAlert, Error, TAcknowledgeInput>;
	resolve: UseMutationResult<TAlert, Error, TResolveInput>;
};

const STATUSES: TAlertStatusFilter[] = [
	ALERT_STATUS_FILTER.ACTIVE,
	ALERT_STATUS_FILTER.NEW,
	ALERT_STATUS_FILTER.ACKNOWLEDGED,
	ALERT_STATUS_FILTER.RESOLVED,
	ALERT_STATUS_FILTER.ALL,
];
const KINDS: TAlertKindFilter[] = [
	ALERT_KIND_FILTER.ALL,
	ALERT_KIND_FILTER.MACHINE,
	ALERT_KIND_FILTER.SENSOR,
];

export const parseStatus = (raw: string | null): TAlertStatusFilter =>
	A.find(STATUSES, (value: TAlertStatusFilter): boolean => value === raw) ?? ALERT_STATUS_FILTER.ACTIVE;

export const parseKind = (raw: string | null): TAlertKindFilter =>
	A.find(KINDS, (value: TAlertKindFilter): boolean => value === raw) ?? ALERT_KIND_FILTER.ALL;

export const useAlerts = (): TAlertsScreen => {
	const [params, setParams] = useSearchParams();
	const status = parseStatus(params.get(SEARCH.STATUS));
	const kind = parseKind(params.get(SEARCH.KIND));
	const selectedId = params.get(SEARCH.ALERT);
	const client = useQueryClient();
	const update = (key: string, value: string | null): void => {
		const next = new URLSearchParams(params);
		next.delete(key);
		if (value !== null) {
			next.set(key, value);
		}
		setParams(next, { replace: true });
	};
	const list = useQuery({
		queryKey: queryKey.alerts(status, kind),
		queryFn: (): Promise<TAlertList> =>
			getJson<TAlertList>(withQuery(API_PATH.ALERTS, { [SEARCH.STATUS]: status, [SEARCH.KIND]: kind })),
		placeholderData: (previous: TAlertList | undefined): TAlertList | undefined => previous,
	});
	const detail = useQuery({
		queryKey: queryKey.alert(selectedId ?? ""),
		queryFn: (): Promise<TAlert> => getJson<TAlert>(apiAlert(selectedId ?? "")),
		enabled: selectedId !== null,
	});
	const precision = useQuery({
		queryKey: queryKey.precision(),
		queryFn: (): Promise<TPrecision> => getJson<TPrecision>(API_PATH.PRECISION),
	});
	const refresh = async (): Promise<void> => {
		await A.reduce(
			[QUERY_ROOT.ALERTS, QUERY_ROOT.ALERT, QUERY_ROOT.PRECISION, QUERY_ROOT.PLANT, QUERY_ROOT.ASSET],
			Promise.resolve(),
			(chain: Promise<void>, root: string): Promise<void> =>
				chain.then((): Promise<void> => client.invalidateQueries({ queryKey: [root] })),
		);
	};
	const acknowledge = useMutation({
		mutationFn: (input: TAcknowledgeInput): Promise<TAlert> =>
			postJson<TAlert>(apiAlert(selectedId ?? "", API_PART.ACKNOWLEDGE), input),
		onSuccess: refresh,
	});
	const resolve = useMutation({
		mutationFn: (input: TResolveInput): Promise<TAlert> =>
			postJson<TAlert>(apiAlert(selectedId ?? "", API_PART.RESOLVE), input),
		onSuccess: refresh,
	});
	return {
		status,
		kind,
		selectedId,
		setStatus: (next: TAlertStatusFilter): void => update(SEARCH.STATUS, next),
		setKind: (next: TAlertKindFilter): void => update(SEARCH.KIND, next),
		select: (alertId: string): void => update(SEARCH.ALERT, alertId),
		list: toView(list),
		detail: selectedId === null ? null : toView(detail),
		precision: toView(precision),
		acknowledge,
		resolve,
	};
};
