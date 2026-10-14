import { useQuery } from "@tanstack/react-query";
import { getJson } from "../../../lib/api-client";
import { type TView, toView } from "../../../lib/view";
import { API_PATH } from "../../../shared/paths";
import { queryKey } from "../../../shared/query-keys";
import type { TReport } from "../../../shared/types/insight";

export const useReport = (): TView<TReport> =>
	toView(
		useQuery({
			queryKey: queryKey.report(),
			queryFn: (): Promise<TReport> => getJson<TReport>(API_PATH.REPORT),
		}),
	);
