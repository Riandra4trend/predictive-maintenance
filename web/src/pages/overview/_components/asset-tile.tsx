import { A } from "@mobily/ts-belt";
import type { FC, ReactElement } from "react";
import { Link } from "react-router-dom";
import { Sparkline } from "../../../components/charts/sparkline";
import { StateBadge } from "../../../components/state-badge";
import { formatIndex, formatRange } from "../../../lib/format";
import { stateTone } from "../../../lib/tone";
import { REGIME_SHORT_LABEL, SENSOR_STATUS_LABEL, SIGNAL_LABEL } from "../../../messages/domain/message";
import { FORMAT_MESSAGE } from "../../../messages/format/message";
import { OVERVIEW_MESSAGE } from "../../../messages/overview/message";
import { ASSET_STATE } from "../../../shared/domain";
import { assetRoute } from "../../../shared/paths";
import type { TAssetTile, TSensorIssue } from "../../../shared/types/plant";
import { PALETTE } from "../../../theme/tokens";
import styles from "./overview.module.css";

type TAssetTileProps = { tile: TAssetTile };

export const AssetTileCard: FC<TAssetTileProps> = (props): ReactElement => {
	const tile = props.tile;
	const accent = tile.state === ASSET_STATE.ALARM ? PALETTE.ALARM : PALETTE.WARNING;
	const rul = tile.rul;
	return (
		<Link to={assetRoute(tile.asset_id)} className={`${styles.tile} ${styles[stateTone(tile.state)]}`}>
			<span className={styles.tileHead}>
				<span className={styles.tag}>{tile.asset_id}</span>
				<span className={styles.name}>{tile.name}</span>
				<StateBadge state={tile.state} />
			</span>
			<Sparkline
				values={tile.trend}
				label={`${tile.asset_id} ${OVERVIEW_MESSAGE.TREND_LABEL}`}
				accent={accent}
			/>
			<span className={styles.tileFacts}>
				<span>
					<span className={styles.factLabel}>{OVERVIEW_MESSAGE.INDEX}</span>
					{tile.anomaly_index === null ? (
						<span className={styles.factNone}>{OVERVIEW_MESSAGE.NOT_SCORED}</span>
					) : (
						<span className={styles.factValue}>{formatIndex(tile.anomaly_index)}</span>
					)}
				</span>
				<span>
					<span className={styles.factLabel}>{OVERVIEW_MESSAGE.RUL}</span>
					{rul ? (
						<span className={styles.factValue}>
							{`${formatRange(rul.p10, rul.p90)} ${OVERVIEW_MESSAGE.RUL_UNIT}`}
						</span>
					) : (
						<span className={styles.factNone}>{OVERVIEW_MESSAGE.NO_ESTIMATE}</span>
					)}
				</span>
				<span className={styles.regime}>
					{tile.regime ? (REGIME_SHORT_LABEL[tile.regime] ?? tile.regime) : null}
				</span>
			</span>
			{tile.top_signal ? (
				<span className={styles.lead}>
					{OVERVIEW_MESSAGE.LEADING} {SIGNAL_LABEL[tile.top_signal]}
				</span>
			) : null}
			{tile.sensor_issues.length > 0 ? (
				<span className={styles.issues}>
					{A.map(tile.sensor_issues, (issue: TSensorIssue) => (
						<span key={issue.signal} className={styles.issue}>
							{`${SIGNAL_LABEL[issue.signal]}${FORMAT_MESSAGE.SEPARATOR}${SENSOR_STATUS_LABEL[issue.status]}`}
						</span>
					))}
				</span>
			) : null}
		</Link>
	);
};
