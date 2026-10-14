import { type UseQueryResult, useQuery } from "@tanstack/react-query";
import { getJson } from "../../lib/api-client";
import { API_PATH } from "../../shared/paths";
import { queryKey } from "../../shared/query-keys";
import type { TPlantOverview } from "../../shared/types/plant";

const REFRESH_MS = 60_000;

export const usePlant = (): UseQueryResult<TPlantOverview> =>
	useQuery({
		queryKey: queryKey.plant(),
		queryFn: (): Promise<TPlantOverview> => getJson<TPlantOverview>(API_PATH.PLANT),
		refetchInterval: REFRESH_MS,
	});

export type TShellFacts = { site: string | null; asOf: number | null; alerts: number; sensors: number };

export const useShellFacts = (): TShellFacts => {
	const plant = usePlant();
	const data = plant.data;
	return {
		site: data?.site.name ?? null,
		asOf: data?.as_of ?? null,
		alerts: data?.kpis.open_machine_alerts ?? 0,
		sensors: data?.kpis.open_sensor_alerts ?? 0,
	};
};
