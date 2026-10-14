import { A } from "@mobily/ts-belt";
import type { FC, ReactElement } from "react";
import { StateBadge } from "../../../components/state-badge";
import { alertTitle } from "../../../lib/alert-text";
import { DATE_STYLE, formatWib } from "../../../lib/format";
import { severityState } from "../../../lib/tone";
import { ALERTS_MESSAGE } from "../../../messages/alerts/message";
import { CONDITION_LABEL, TEAM_LABEL, WORKFLOW_LABEL } from "../../../messages/domain/message";
import { FORMAT_MESSAGE } from "../../../messages/format/message";
import type { TAlert } from "../../../shared/types/alerts";
import styles from "./alerts.module.css";

type TAlertTableProps = { alerts: TAlert[]; selectedId: string | null; onSelect: (alertId: string) => void };

export const AlertTable: FC<TAlertTableProps> = (props): ReactElement => (
	<div className={styles.tableWrap}>
		<table className={styles.table} aria-label={ALERTS_MESSAGE.LIST_LABEL}>
			<thead>
				<tr>
					<th>{ALERTS_MESSAGE.COLUMN_SEVERITY}</th>
					<th>{ALERTS_MESSAGE.COLUMN_ASSET}</th>
					<th>{ALERTS_MESSAGE.COLUMN_WHAT}</th>
					<th>{ALERTS_MESSAGE.COLUMN_OPENED}</th>
					<th>{ALERTS_MESSAGE.COLUMN_STATE}</th>
					<th>{ALERTS_MESSAGE.COLUMN_TEAM}</th>
				</tr>
			</thead>
			<tbody>
				{A.map(props.alerts, (alert: TAlert) => (
					<tr
						key={alert.alert_id}
						className={alert.alert_id === props.selectedId ? styles.selected : styles.row}
						onClick={(): void => props.onSelect(alert.alert_id)}
					>
						<td>
							<StateBadge state={severityState(alert.severity)} />
						</td>
						<td className={styles.asset}>{alert.asset_id}</td>
						<td>
							<button
								type="button"
								className={styles.rowButton}
								onClick={(): void => props.onSelect(alert.alert_id)}
							>
								{alertTitle(alert)}
							</button>
						</td>
						<td className={styles.time}>{formatWib(alert.opened_at, DATE_STYLE.DATETIME)}</td>
						<td className={styles.state}>
							{`${WORKFLOW_LABEL[alert.workflow]}${FORMAT_MESSAGE.SEPARATOR}${CONDITION_LABEL[alert.condition]}`}
						</td>
						<td className={styles.team}>{TEAM_LABEL[alert.route]}</td>
					</tr>
				))}
			</tbody>
		</table>
	</div>
);
