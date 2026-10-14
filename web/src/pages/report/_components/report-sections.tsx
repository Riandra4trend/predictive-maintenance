import { A } from "@mobily/ts-belt";
import type { FC, ReactElement } from "react";
import { KpiTile, Panel } from "../../../components/layout";
import { formatHours, formatNumber, formatPercent } from "../../../lib/format";
import { FAULT_LABEL } from "../../../messages/domain/message";
import { FORMAT_MESSAGE } from "../../../messages/format/message";
import { REPORT_MESSAGE } from "../../../messages/report/message";
import type {
	TDetectionMetrics,
	TFaultMetric,
	TLifeBucket,
	TRulMetrics,
} from "../../../shared/types/insight";
import styles from "./report.module.css";

const of = (part: number, whole: number): string => `${part} ${REPORT_MESSAGE.OF} ${whole}`;

type TDetectionProps = { detection: TDetectionMetrics; target: number };

export const DetectionSection: FC<TDetectionProps> = (props): ReactElement => {
	const d = props.detection;
	return (
		<Panel title={REPORT_MESSAGE.DETECTION}>
			<div className={styles.tiles}>
				<KpiTile
					label={REPORT_MESSAGE.RECALL}
					value={formatPercent(d.recall)}
					hint={of(d.detected, d.machine_faults)}
				/>
				<KpiTile
					label={REPORT_MESSAGE.PRECISION}
					value={formatPercent(d.precision)}
					hint={of(d.true_alerts, d.machine_alerts)}
				/>
				<KpiTile
					label={REPORT_MESSAGE.FALSE_RATE}
					value={formatNumber(d.false_alerts_per_asset_day, 4)}
					hint={`${REPORT_MESSAGE.TARGET} ${formatNumber(props.target, 2)}${FORMAT_MESSAGE.SEPARATOR}${formatNumber(d.asset_days, 0)} ${REPORT_MESSAGE.ASSET_DAYS}`}
				/>
				<KpiTile label={REPORT_MESSAGE.DELAY} value={formatHours(d.median_delay_hours)} />
				<KpiTile
					label={REPORT_MESSAGE.LEAD}
					value={formatHours(d.median_lead_hours_before_limit)}
					hint={`${d.bearing_faults_with_lead_time} ${REPORT_MESSAGE.BEARING_FAULTS}`}
				/>
			</div>
			<table className={styles.table}>
				<thead>
					<tr>
						<th>{REPORT_MESSAGE.FAULT}</th>
						<th>{REPORT_MESSAGE.INJECTED}</th>
						<th>{REPORT_MESSAGE.DETECTED}</th>
						<th>{REPORT_MESSAGE.MEDIAN_DELAY}</th>
					</tr>
				</thead>
				<tbody>
					{A.map(d.by_fault, (row: TFaultMetric) => (
						<tr key={row.fault}>
							<td>{FAULT_LABEL[row.fault] ?? row.fault}</td>
							<td>{row.injected}</td>
							<td>{row.detected}</td>
							<td>{formatHours(row.median_delay_hours)}</td>
						</tr>
					))}
				</tbody>
			</table>
		</Panel>
	);
};

type TSensorProps = { detection: TDetectionMetrics };

export const SensorSection: FC<TSensorProps> = (props): ReactElement => {
	const d = props.detection;
	return (
		<Panel title={REPORT_MESSAGE.SENSORS}>
			<div className={styles.tiles}>
				<KpiTile
					label={REPORT_MESSAGE.REJECTION}
					value={formatPercent(d.sensor_rejection_rate)}
					hint={of(d.sensor_rejected, d.sensor_faults)}
				/>
				<KpiTile
					label={REPORT_MESSAGE.IDENTIFIED}
					value={formatPercent(d.sensor_identification_rate)}
					hint={of(d.sensor_type_correct, d.sensor_faults)}
				/>
				<KpiTile label={REPORT_MESSAGE.FALSE_SENSOR} value={String(d.false_sensor_alerts)} />
			</div>
		</Panel>
	);
};

type TRulProps = { rul: TRulMetrics };

export const RulSection: FC<TRulProps> = (props): ReactElement => {
	const r = props.rul;
	return (
		<Panel title={REPORT_MESSAGE.RUL}>
			<div className={styles.tiles}>
				<KpiTile
					label={REPORT_MESSAGE.RMSE}
					value={formatHours(r.rmse_hours)}
					hint={`${formatNumber(r.estimates, 0)} ${REPORT_MESSAGE.ESTIMATES_HINT}`}
				/>
				<KpiTile label={REPORT_MESSAGE.MAE} value={formatHours(r.mae_hours)} />
				<KpiTile label={REPORT_MESSAGE.COVERAGE} value={formatPercent(r.p10_p90_coverage)} />
				<KpiTile
					label={REPORT_MESSAGE.HORIZON}
					value={formatHours(r.mean_prognostic_horizon_hours)}
					hint={`${formatPercent(r.mean_prognostic_horizon_share_of_life)} ${REPORT_MESSAGE.OF_LIFE}`}
				/>
			</div>
			<table className={styles.table}>
				<thead>
					<tr>
						<th>{REPORT_MESSAGE.LIFE_USED}</th>
						<th>{REPORT_MESSAGE.RMSE}</th>
						<th>{REPORT_MESSAGE.ESTIMATES}</th>
					</tr>
				</thead>
				<tbody>
					{A.map(r.rmse_by_life_used, (row: TLifeBucket) => (
						<tr key={row.from}>
							<td>{`${formatPercent(row.from)} ${FORMAT_MESSAGE.TO} ${formatPercent(row.to)}`}</td>
							<td>{formatHours(row.rmse_hours)}</td>
							<td>{row.estimates}</td>
						</tr>
					))}
				</tbody>
			</table>
		</Panel>
	);
};
