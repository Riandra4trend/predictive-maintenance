import { A } from "@mobily/ts-belt";
import { useQuery } from "@tanstack/react-query";
import { useSearchParams } from "react-router-dom";
import { usePlant } from "../../../app/_hooks/use-plant";
import { getJson } from "../../../lib/api-client";
import { mapView, type TView, toView } from "../../../lib/view";
import { API_PART, apiAsset, SEARCH } from "../../../shared/paths";
import { queryKey } from "../../../shared/query-keys";
import type { TRulDetail } from "../../../shared/types/insight";
import type { TArea, TAssetTile, TPlantOverview } from "../../../shared/types/plant";

export type TRulScreen = {
	candidates: TView<readonly TAssetTile[]>;
	selectedId: string | null;
	select: (assetId: string) => void;
	detail: TView<TRulDetail> | null;
};

export const degrading = (overview: TPlantOverview): readonly TAssetTile[] =>
	A.sortBy(
		A.filter(
			A.flat(A.map(overview.areas, (area: TArea): TAssetTile[] => area.assets)),
			(tile: TAssetTile): boolean => tile.rul !== null,
		),
		(tile: TAssetTile): number => tile.rul?.p50 ?? Number.POSITIVE_INFINITY,
	);

export const useRul = (): TRulScreen => {
	const plant = usePlant();
	const [params, setParams] = useSearchParams();
	const candidates = mapView(toView(plant), degrading);
	const fallback = plant.data ? (A.head(degrading(plant.data))?.asset_id ?? null) : null;
	const selectedId = params.get(SEARCH.ASSET) ?? fallback;
	const detail = useQuery({
		queryKey: queryKey.rul(selectedId ?? ""),
		queryFn: (): Promise<TRulDetail> => getJson<TRulDetail>(apiAsset(selectedId ?? "", API_PART.RUL)),
		enabled: selectedId !== null,
	});
	return {
		candidates,
		selectedId,
		select: (assetId: string): void => setParams({ [SEARCH.ASSET]: assetId }, { replace: true }),
		detail: selectedId === null ? null : toView(detail),
	};
};
