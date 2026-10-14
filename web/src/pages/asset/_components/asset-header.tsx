import type { FC, ReactElement } from "react";
import { Link } from "react-router-dom";
import { PageHeader } from "../../../components/layout";
import { Segmented, type TSegmentOption } from "../../../components/segmented";
import { StateBadge } from "../../../components/state-badge";
import { formatIndex, formatNumber, formatPercent, unitLabel } from "../../../lib/format";
import { ASSET_MESSAGE } from "../../../messages/asset/message";
import { ASSET_TYPE_LABEL, REGIME_LABEL } from "../../../messages/domain/message";
import { FORMAT_MESSAGE } from "../../../messages/format/message";
import { RANGE_HOURS, SIGNAL, type TRangeHours } from "../../../shared/domain";
import { ROUTE } from "../../../shared/paths";
import type { TAssetDetail } from "../../../shared/types/asset";
import styles from "./asset.module.css";

const RANGE_OPTIONS: TSegmentOption<TRangeHours>[] = [
	{ value: RANGE_HOURS.DAY, label: ASSET_MESSAGE.RANGE_DAY },
	{ value: RANGE_HOURS.THREE_DAYS, label: ASSET_MESSAGE.RANGE_3D },
	{ value: RANGE_HOURS.WEEK, label: ASSET_MESSAGE.RANGE_WEEK },
	{ value: RANGE_HOURS.FOUR_WEEKS, label: ASSET_MESSAGE.RANGE_4W },
];

type TAssetHeaderProps = { detail: TAssetDetail; hours: TRangeHours; onHours: (hours: TRangeHours) => void };

type TFactProps = { label: string; value: string };

const Fact: FC<TFactProps> = (props): ReactElement => (
	<span className={styles.fact}>
		<span className={styles.factLabel}>{props.label}</span>
		<span className={styles.factValue}>{props.value}</span>
	</span>
);

export const AssetHeader: FC<TAssetHeaderProps> = (props): ReactElement => {
	const asset = props.detail.asset;
	const latest = props.detail.latest;
	return (
		<>
			<PageHeader
				lead={
					<Link to={ROUTE.OVERVIEW} className={styles.crumb}>
						{ASSET_MESSAGE.BREADCRUMB}
					</Link>
				}
				title={`${asset.asset_id}${FORMAT_MESSAGE.SEPARATOR}${asset.name}`}
				subtitle={`${ASSET_TYPE_LABEL[asset.asset_type] ?? asset.asset_type}${FORMAT_MESSAGE.SEPARATOR}${asset.area}`}
				aside={
					<Segmented
						label={ASSET_MESSAGE.RANGE_LABEL}
						value={props.hours}
						options={RANGE_OPTIONS}
						onChange={props.onHours}
					/>
				}
			/>
			<div className={styles.facts}>
				<StateBadge state={props.detail.state} />
				<Fact
					label={ASSET_MESSAGE.REGIME_NOW}
					value={latest ? (REGIME_LABEL[latest.regime] ?? latest.regime) : FORMAT_MESSAGE.DASH}
				/>
				<Fact label={ASSET_MESSAGE.INDEX_NOW} value={formatIndex(latest?.anomaly_index)} />
				<Fact label={ASSET_MESSAGE.DUTY} value={formatPercent(props.detail.duty_fraction_7d)} />
				<Fact
					label={ASSET_MESSAGE.LIMIT_VIB}
					value={`${formatNumber(asset.vibration_limit, 1)} ${unitLabel(asset.units[SIGNAL.VIBRATION])}`}
				/>
				<Fact label={ASSET_MESSAGE.MODEL_VERSION} value={String(props.detail.model.version)} />
			</div>
		</>
	);
};
