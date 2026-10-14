import { A } from "@mobily/ts-belt";
import { useSearchParams } from "react-router-dom";
import { match } from "ts-pattern";
import { usePlant } from "../../../app/_hooks/use-plant";
import { needsAttention } from "../../../lib/tone";
import { mapView, type TView, toView } from "../../../lib/view";
import { ASSET_STATE, STATE_FILTER, STATE_ORDER, type TStateFilter } from "../../../shared/domain";
import { SEARCH } from "../../../shared/paths";
import type { TArea, TAssetTile, TPlantOverview } from "../../../shared/types/plant";

export type TOverviewData = { overview: TPlantOverview; areas: TArea[] };

export type TOverview = {
	view: TView<TOverviewData>;
	filter: TStateFilter;
	setFilter: (filter: TStateFilter) => void;
};

const FILTERS: TStateFilter[] = [
	STATE_FILTER.ALL,
	STATE_FILTER.ATTENTION,
	STATE_FILTER.SENSORS,
	STATE_FILTER.STOPPED,
];

export const parseFilter = (raw: string | null): TStateFilter =>
	A.find(FILTERS, (filter: TStateFilter): boolean => filter === raw) ?? STATE_FILTER.ALL;

export const keepTile = (tile: TAssetTile, filter: TStateFilter): boolean =>
	match(filter)
		.with(STATE_FILTER.ALL, (): boolean => true)
		.with(STATE_FILTER.ATTENTION, (): boolean => needsAttention(tile.state))
		.with(
			STATE_FILTER.SENSORS,
			(): boolean => tile.state === ASSET_STATE.ADVISORY || tile.sensor_issues.length > 0,
		)
		.with(STATE_FILTER.STOPPED, (): boolean => tile.state === ASSET_STATE.STOPPED)
		.exhaustive();

const sortKey = (tile: TAssetTile): string => `${String(STATE_ORDER.indexOf(tile.state))}${tile.asset_id}`;

export const arrangeAreas = (areas: TArea[], filter: TStateFilter): TArea[] =>
	A.filter(
		A.map(
			areas,
			(area: TArea): TArea => ({
				name: area.name,
				assets: A.sortBy(
					A.filter(area.assets, (tile: TAssetTile): boolean => keepTile(tile, filter)),
					sortKey,
				) as TAssetTile[],
			}),
		),
		(area: TArea): boolean => area.assets.length > 0,
	) as TArea[];

export const useOverview = (): TOverview => {
	const plant = usePlant();
	const [params, setParams] = useSearchParams();
	const filter = parseFilter(params.get(SEARCH.FILTER));
	const setFilter = (next: TStateFilter): void => {
		setParams(next === STATE_FILTER.ALL ? {} : { [SEARCH.FILTER]: next }, { replace: true });
	};
	const view = mapView(
		toView(plant),
		(overview: TPlantOverview): TOverviewData => ({
			overview,
			areas: arrangeAreas(overview.areas, filter),
		}),
	);
	return { view, filter, setFilter };
};
