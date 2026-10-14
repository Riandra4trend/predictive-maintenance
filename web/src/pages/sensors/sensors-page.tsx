import { A } from "@mobily/ts-belt";
import { type FC, Fragment, type ReactElement } from "react";
import { Link } from "react-router-dom";
import { match, P } from "ts-pattern";
import { PageHeader, Panel } from "../../components/layout";
import { StateBadge } from "../../components/state-badge";
import { StateIcon } from "../../components/state-icon";
import { ViewState } from "../../components/view-state";
import { alertTitle } from "../../lib/alert-text";
import { DATE_STYLE, formatPercent, formatWib } from "../../lib/format";
import { isSensorIssue } from "../../lib/series";
import { SHAPE, severityState } from "../../lib/tone";
import {
	SENSOR_STATUS_HINT,
	SENSOR_STATUS_LABEL,
	SIGNAL_SHORT,
	WORKFLOW_LABEL,
} from "../../messages/domain/message";
import { FORMAT_MESSAGE } from "../../messages/format/message";
import { SENSORS_MESSAGE } from "../../messages/sensors/message";
import { SENSOR_STATUS, type TSensorStatus, type TSignal } from "../../shared/domain";
import { assetRoute } from "../../shared/paths";
import type { TAlert } from "../../shared/types/alerts";
import type { TSensorCell, TSensorRow } from "../../shared/types/insight";
import { type TSensorGroup, type TSensorsData, useSensors } from "./_hooks/use-sensors";
import styles from "./sensors.module.css";

type TCellProps = { cell: TSensorCell };

const cellClass = (status: TSensorStatus): string =>
	match(status)
		.with(P.when(isSensorIssue), (): string => styles.issue ?? "")
		.with(SENSOR_STATUS.GAP, (): string => styles.gap ?? "")
		.otherwise((): string => styles.ok ?? "");

const Cell: FC<TCellProps> = (props): ReactElement => (
	<td title={SENSOR_STATUS_HINT[props.cell.status]}>
		<span className={cellClass(props.cell.status)}>
			{isSensorIssue(props.cell.status) ? <StateIcon shape={SHAPE.CIRCLE} size={12} /> : null}
			{SENSOR_STATUS_LABEL[props.cell.status]}
		</span>
		<span className={styles.coverage}>{formatPercent(props.cell.coverage)}</span>
	</td>
);

type TMatrixProps = { data: TSensorsData };

const Matrix: FC<TMatrixProps> = (props): ReactElement => (
	<div className={styles.wrap}>
		<table className={styles.matrix}>
			<thead>
				<tr>
					<th>{SENSORS_MESSAGE.MATRIX_ASSET}</th>
					{A.map(props.data.matrix.signals, (signal: TSignal) => (
						<th key={signal}>{SIGNAL_SHORT[signal]}</th>
					))}
				</tr>
			</thead>
			<tbody>
				{A.map(props.data.groups, (group: TSensorGroup) => (
					<Fragment key={group.area}>
						<tr className={styles.group}>
							<th colSpan={props.data.matrix.signals.length + 1}>{group.area}</th>
						</tr>
						{A.map(group.rows, (row: TSensorRow) => (
							<tr key={row.asset_id}>
								<th className={styles.assetCell}>
									<Link to={assetRoute(row.asset_id)}>{row.asset_id}</Link>
									<span>{row.name}</span>
								</th>
								{A.map(row.cells, (cell: TSensorCell) => (
									<Cell key={cell.signal} cell={cell} />
								))}
							</tr>
						))}
					</Fragment>
				))}
			</tbody>
		</table>
	</div>
);

type TAdvisoriesProps = { alerts: readonly TAlert[] };

const Advisories: FC<TAdvisoriesProps> = (props): ReactElement =>
	props.alerts.length === 0 ? (
		<p className={styles.empty}>{SENSORS_MESSAGE.ADVISORIES_EMPTY}</p>
	) : (
		<ul className={styles.list}>
			{A.map(props.alerts, (alert: TAlert) => (
				<li key={alert.alert_id} className={styles.item}>
					<StateBadge state={severityState(alert.severity)} />
					<span className={styles.itemText}>
						<span
							className={styles.itemTitle}
						>{`${alert.asset_id}${FORMAT_MESSAGE.SEPARATOR}${alertTitle(alert)}`}</span>
						<span className={styles.itemMeta}>
							{`${SENSORS_MESSAGE.SINCE} ${formatWib(alert.opened_at, DATE_STYLE.DATETIME)}${FORMAT_MESSAGE.SEPARATOR}${WORKFLOW_LABEL[alert.workflow]}`}
						</span>
					</span>
				</li>
			))}
		</ul>
	);

export const SensorsPage: FC = (): ReactElement => {
	const view = useSensors();
	return (
		<>
			<PageHeader title={SENSORS_MESSAGE.TITLE} subtitle={SENSORS_MESSAGE.SUBTITLE} />
			<ViewState view={view} label={SENSORS_MESSAGE.TITLE} lines={10}>
				{(data: TSensorsData): ReactElement => (
					<div className={styles.layout}>
						<Panel title={SENSORS_MESSAGE.MATRIX_TITLE}>
							<Matrix data={data} />
						</Panel>
						<Panel title={SENSORS_MESSAGE.ADVISORIES_TITLE}>
							<Advisories alerts={data.open} />
						</Panel>
					</div>
				)}
			</ViewState>
		</>
	);
};
