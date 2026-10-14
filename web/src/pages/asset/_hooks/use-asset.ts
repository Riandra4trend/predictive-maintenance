import { A } from "@mobily/ts-belt";
import { type UseMutationResult, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useParams, useSearchParams } from "react-router-dom";
import { getJson, postJson } from "../../../lib/api-client";
import { type TView, toView } from "../../../lib/view";
import { RANGE_HOURS, type TRangeHours } from "../../../shared/domain";
import { API_PART, apiAsset, SEARCH, withQuery } from "../../../shared/paths";
import { QUERY_ROOT, queryKey } from "../../../shared/query-keys";
import type { TAssetDetail, TSignalSeries, TWindowSeries } from "../../../shared/types/asset";

export type TRetrainOutcome = {
	asset_id: string;
	previous_version: number;
	version: number;
	windows: number;
};

export type TAssetScreen = {
	assetId: string;
	hours: TRangeHours;
	setHours: (hours: TRangeHours) => void;
	detail: TView<TAssetDetail>;
	windows: TView<TWindowSeries>;
	signals: TView<TSignalSeries>;
	hoverTime: number | null;
	setHoverTime: (time: number | null) => void;
	retrain: UseMutationResult<TRetrainOutcome, Error, void>;
};

const RANGES: TRangeHours[] = [
	RANGE_HOURS.DAY,
	RANGE_HOURS.THREE_DAYS,
	RANGE_HOURS.WEEK,
	RANGE_HOURS.FOUR_WEEKS,
];

export const parseHours = (raw: string | null): TRangeHours =>
	A.find(RANGES, (hours: TRangeHours): boolean => String(hours) === raw) ?? RANGE_HOURS.WEEK;

export const useAsset = (): TAssetScreen => {
	const assetId = useParams().assetId ?? "";
	const [params, setParams] = useSearchParams();
	const hours = parseHours(params.get(SEARCH.HOURS));
	const [hoverTime, setHoverTime] = useState<number | null>(null);
	const client = useQueryClient();
	const detail = useQuery({
		queryKey: queryKey.asset(assetId),
		queryFn: (): Promise<TAssetDetail> => getJson<TAssetDetail>(apiAsset(assetId)),
	});
	const windows = useQuery({
		queryKey: queryKey.windows(assetId, hours),
		queryFn: (): Promise<TWindowSeries> =>
			getJson<TWindowSeries>(
				withQuery(apiAsset(assetId, API_PART.WINDOWS), { [SEARCH.HOURS]: String(hours) }),
			),
		placeholderData: (previous: TWindowSeries | undefined): TWindowSeries | undefined => previous,
	});
	const signals = useQuery({
		queryKey: queryKey.signals(assetId, hours),
		queryFn: (): Promise<TSignalSeries> =>
			getJson<TSignalSeries>(
				withQuery(apiAsset(assetId, API_PART.SIGNALS), { [SEARCH.HOURS]: String(hours) }),
			),
		placeholderData: (previous: TSignalSeries | undefined): TSignalSeries | undefined => previous,
	});
	const retrain = useMutation({
		mutationFn: (): Promise<TRetrainOutcome> =>
			postJson<TRetrainOutcome>(apiAsset(assetId, API_PART.RETRAIN), {}),
		onSuccess: async (): Promise<void> => {
			await client.invalidateQueries({ queryKey: [QUERY_ROOT.ASSET, assetId] });
		},
	});
	return {
		assetId,
		hours,
		setHours: (next: TRangeHours): void =>
			setParams(next === RANGE_HOURS.WEEK ? {} : { [SEARCH.HOURS]: String(next) }, { replace: true }),
		detail: toView(detail),
		windows: toView(windows),
		signals: toView(signals),
		hoverTime,
		setHoverTime,
		retrain,
	};
};
