import { A } from "@mobily/ts-belt";
import { useQuery } from "@tanstack/react-query";
import { getJson } from "../../../lib/api-client";
import { isSensorIssue } from "../../../lib/series";
import { mapView, type TView, toView } from "../../../lib/view";
import { WORKFLOW } from "../../../shared/domain";
import { API_PATH } from "../../../shared/paths";
import { queryKey } from "../../../shared/query-keys";
import type { TAlert } from "../../../shared/types/alerts";
import type { TSensorCell, TSensorMatrix, TSensorRow } from "../../../shared/types/insight";

export type TSensorGroup = { area: string; rows: TSensorRow[] };

export type TSensorsData = {
	matrix: TSensorMatrix;
	groups: TSensorGroup[];
	open: readonly TAlert[];
	issues: number;
};

export const groupByArea = (rows: TSensorRow[]): TSensorGroup[] =>
	A.reduce(rows, [] as TSensorGroup[], (groups: TSensorGroup[], row: TSensorRow): TSensorGroup[] => {
		const last = groups[groups.length - 1];
		if (last !== undefined && last.area === row.area) {
			last.rows.push(row);
			return groups;
		}
		groups.push({ area: row.area, rows: [row] });
		return groups;
	});

const countIssues = (rows: TSensorRow[]): number =>
	A.reduce(
		rows,
		0,
		(total: number, row: TSensorRow): number =>
			total + A.filter(row.cells, (cell: TSensorCell): boolean => isSensorIssue(cell.status)).length,
	);

export const useSensors = (): TView<TSensorsData> => {
	const query = useQuery({
		queryKey: queryKey.sensors(),
		queryFn: (): Promise<TSensorMatrix> => getJson<TSensorMatrix>(API_PATH.SENSORS),
	});
	return mapView(
		toView(query),
		(matrix: TSensorMatrix): TSensorsData => ({
			matrix,
			groups: groupByArea(matrix.assets),
			open: A.filter(matrix.alerts, (alert: TAlert): boolean => alert.workflow !== WORKFLOW.RESOLVED),
			issues: countIssues(matrix.assets),
		}),
	);
};
