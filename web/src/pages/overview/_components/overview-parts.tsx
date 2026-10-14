import { A } from "@mobily/ts-belt";
import type { FC, ReactElement } from "react";
import { KpiTile } from "../../../components/layout";
import { Segmented, type TSegmentOption } from "../../../components/segmented";
import { StateIcon } from "../../../components/state-icon";
import { formatNumber } from "../../../lib/format";
import { SHAPE } from "../../../lib/tone";
import { OVERVIEW_MESSAGE } from "../../../messages/overview/message";
import { STATE_FILTER, type TStateFilter } from "../../../shared/domain";
import type { TArea, TAssetTile, TKpis } from "../../../shared/types/plant";
import { AssetTileCard } from "./asset-tile";
import styles from "./overview.module.css";

type TKpiStripProps = { kpis: TKpis };

export const KpiStrip: FC<TKpiStripProps> = (props): ReactElement => (
	<div className={styles.kpis}>
		<KpiTile
			label={OVERVIEW_MESSAGE.KPI_ASSETS}
			value={formatNumber(props.kpis.assets, 0)}
			hint={OVERVIEW_MESSAGE.KPI_ASSETS_HINT}
		/>
		<KpiTile
			label={OVERVIEW_MESSAGE.KPI_ALARM}
			value={formatNumber(props.kpis.alarm, 0)}
			hint={OVERVIEW_MESSAGE.KPI_ALARM_HINT}
			accent={props.kpis.alarm > 0 ? <StateIcon shape={SHAPE.TRIANGLE} size={18} /> : null}
		/>
		<KpiTile
			label={OVERVIEW_MESSAGE.KPI_WARNING}
			value={formatNumber(props.kpis.warning, 0)}
			hint={OVERVIEW_MESSAGE.KPI_WARNING_HINT}
			accent={props.kpis.warning > 0 ? <StateIcon shape={SHAPE.DIAMOND} size={18} /> : null}
		/>
		<KpiTile
			label={OVERVIEW_MESSAGE.KPI_SENSOR}
			value={formatNumber(props.kpis.open_sensor_alerts, 0)}
			hint={OVERVIEW_MESSAGE.KPI_SENSOR_HINT}
			accent={props.kpis.open_sensor_alerts > 0 ? <StateIcon shape={SHAPE.CIRCLE} size={18} /> : null}
		/>
		<KpiTile
			label={OVERVIEW_MESSAGE.KPI_RUL}
			value={formatNumber(props.kpis.estimates, 0)}
			hint={OVERVIEW_MESSAGE.KPI_RUL_HINT}
		/>
	</div>
);

const FILTER_OPTIONS: TSegmentOption<TStateFilter>[] = [
	{ value: STATE_FILTER.ALL, label: OVERVIEW_MESSAGE.FILTER_ALL },
	{ value: STATE_FILTER.ATTENTION, label: OVERVIEW_MESSAGE.FILTER_ATTENTION },
	{ value: STATE_FILTER.SENSORS, label: OVERVIEW_MESSAGE.FILTER_SENSORS },
	{ value: STATE_FILTER.STOPPED, label: OVERVIEW_MESSAGE.FILTER_STOPPED },
];

type TFilterBarProps = { value: TStateFilter; onChange: (value: TStateFilter) => void };

export const FilterBar: FC<TFilterBarProps> = (props): ReactElement => (
	<div className={styles.filters}>
		<Segmented
			label={OVERVIEW_MESSAGE.FILTER_LABEL}
			value={props.value}
			options={FILTER_OPTIONS}
			onChange={props.onChange}
		/>
	</div>
);

type TAreaSectionProps = { area: TArea };

export const AreaSection: FC<TAreaSectionProps> = (props): ReactElement => (
	<section className={styles.area} aria-label={props.area.name}>
		<h2 className={styles.areaTitle}>
			{props.area.name}
			<span className={styles.areaCount}>
				{props.area.assets.length} {OVERVIEW_MESSAGE.AREA_COUNT}
			</span>
		</h2>
		<div className={styles.grid}>
			{A.map(props.area.assets, (tile: TAssetTile) => (
				<AssetTileCard key={tile.asset_id} tile={tile} />
			))}
		</div>
	</section>
);
