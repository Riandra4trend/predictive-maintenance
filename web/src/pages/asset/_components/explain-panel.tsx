import { A } from "@mobily/ts-belt";
import type { FC, ReactElement } from "react";
import { ContributionBars, type TShare } from "../../../components/charts/bars";
import { Panel } from "../../../components/layout";
import { StateIcon } from "../../../components/state-icon";
import { formatPercent, formatReading } from "../../../lib/format";
import { isSensorIssue } from "../../../lib/series";
import { SHAPE } from "../../../lib/tone";
import { ASSET_MESSAGE } from "../../../messages/asset/message";
import { SENSOR_STATUS_HINT, SENSOR_STATUS_LABEL, SIGNAL_LABEL } from "../../../messages/domain/message";
import { EXPLAINED } from "../../../shared/domain";
import type { TLatestWindow, TSignalReading } from "../../../shared/types/asset";
import styles from "./asset.module.css";

type TExplainPanelProps = { latest: TLatestWindow | null };

const shares = (latest: TLatestWindow): readonly TShare[] =>
	A.map(
		A.filter(latest.signals, (reading: TSignalReading): boolean => (reading.contribution ?? 0) > 0),
		(reading: TSignalReading): TShare => ({ signal: reading.signal, share: reading.contribution ?? 0 }),
	);

export const ExplainPanel: FC<TExplainPanelProps> = (props): ReactElement => {
	const latest = props.latest;
	const rows = latest?.scored ? shares(latest) : [];
	return (
		<Panel title={ASSET_MESSAGE.EXPLAIN_TITLE}>
			{rows.length === 0 ? (
				<p className={styles.note}>{ASSET_MESSAGE.EXPLAIN_NONE}</p>
			) : (
				<>
					<p className={styles.note}>
						{latest?.explained_by === EXPLAINED.LEVEL
							? ASSET_MESSAGE.EXPLAIN_LEVEL
							: ASSET_MESSAGE.EXPLAIN_RELATIONSHIP}
					</p>
					<ContributionBars shares={rows} label={ASSET_MESSAGE.CONTRIBUTION} />
				</>
			)}
		</Panel>
	);
};

type TSensorTableProps = { latest: TLatestWindow | null; units: Record<string, string> };

export const SensorTable: FC<TSensorTableProps> = (props): ReactElement => (
	<Panel title={ASSET_MESSAGE.SENSORS_TITLE}>
		<table className={styles.table}>
			<thead>
				<tr>
					<th>{ASSET_MESSAGE.SENSOR_COLUMN}</th>
					<th>{ASSET_MESSAGE.STATUS_COLUMN}</th>
					<th>{ASSET_MESSAGE.COVERAGE_COLUMN}</th>
					<th>{ASSET_MESSAGE.LATEST_COLUMN}</th>
				</tr>
			</thead>
			<tbody>
				{A.map(props.latest?.signals ?? [], (reading: TSignalReading) => (
					<tr key={reading.signal}>
						<td>{SIGNAL_LABEL[reading.signal]}</td>
						<td title={SENSOR_STATUS_HINT[reading.status]}>
							<span className={isSensorIssue(reading.status) ? styles.issue : styles.ok}>
								{isSensorIssue(reading.status) ? <StateIcon shape={SHAPE.CIRCLE} size={12} /> : null}
								{SENSOR_STATUS_LABEL[reading.status]}
							</span>
						</td>
						<td>{formatPercent(reading.coverage)}</td>
						<td>{formatReading(reading.mean, props.units[reading.signal])}</td>
					</tr>
				))}
			</tbody>
		</table>
	</Panel>
);
