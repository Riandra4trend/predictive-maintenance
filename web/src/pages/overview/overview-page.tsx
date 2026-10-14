import { A } from "@mobily/ts-belt";
import type { FC, ReactElement } from "react";
import { PageHeader, Panel } from "../../components/layout";
import { EmptyState } from "../../components/states";
import { ViewState } from "../../components/view-state";
import { OVERVIEW_MESSAGE } from "../../messages/overview/message";
import type { TArea } from "../../shared/types/plant";
import styles from "./_components/overview.module.css";
import { AreaSection, FilterBar, KpiStrip } from "./_components/overview-parts";
import { type TOverviewData, useOverview } from "./_hooks/use-overview";

type TAreasProps = { areas: TArea[] };

const Areas: FC<TAreasProps> = (props): ReactElement =>
	props.areas.length === 0 ? (
		<Panel>
			<EmptyState title={OVERVIEW_MESSAGE.EMPTY_TITLE} body={OVERVIEW_MESSAGE.EMPTY_BODY} />
		</Panel>
	) : (
		<div className={styles.areas}>
			{A.map(props.areas, (area: TArea) => (
				<AreaSection key={area.name} area={area} />
			))}
		</div>
	);

export const OverviewPage: FC = (): ReactElement => {
	const overview = useOverview();
	return (
		<>
			<PageHeader title={OVERVIEW_MESSAGE.TITLE} subtitle={OVERVIEW_MESSAGE.SUBTITLE} />
			<ViewState view={overview.view} label={OVERVIEW_MESSAGE.TITLE} lines={8}>
				{(data: TOverviewData): ReactElement => (
					<>
						<KpiStrip kpis={data.overview.kpis} />
						<FilterBar value={overview.filter} onChange={overview.setFilter} />
						<Areas areas={data.areas} />
					</>
				)}
			</ViewState>
		</>
	);
};
