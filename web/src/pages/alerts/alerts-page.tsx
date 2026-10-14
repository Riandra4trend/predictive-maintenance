import type { FC, ReactElement } from "react";
import { PrecisionChart } from "../../components/charts/bars";
import { PageHeader, Panel } from "../../components/layout";
import { Segmented, type TSegmentOption } from "../../components/segmented";
import { EmptyState } from "../../components/states";
import ui from "../../components/ui.module.css";
import { ViewState } from "../../components/view-state";
import { ALERTS_MESSAGE } from "../../messages/alerts/message";
import {
	ALERT_KIND_FILTER,
	ALERT_STATUS_FILTER,
	type TAlertKindFilter,
	type TAlertStatusFilter,
} from "../../shared/domain";
import { API_PATH } from "../../shared/paths";
import type { TAlert, TAlertList, TPrecision } from "../../shared/types/alerts";
import { AlertDetail } from "./_components/alert-detail";
import { AlertTable } from "./_components/alert-table";
import styles from "./_components/alerts.module.css";
import { type TAlertsScreen, useAlerts } from "./_hooks/use-alerts";

const STATUS_OPTIONS: TSegmentOption<TAlertStatusFilter>[] = [
	{ value: ALERT_STATUS_FILTER.ACTIVE, label: ALERTS_MESSAGE.STATUS_ACTIVE },
	{ value: ALERT_STATUS_FILTER.NEW, label: ALERTS_MESSAGE.STATUS_NEW },
	{ value: ALERT_STATUS_FILTER.ACKNOWLEDGED, label: ALERTS_MESSAGE.STATUS_ACKNOWLEDGED },
	{ value: ALERT_STATUS_FILTER.RESOLVED, label: ALERTS_MESSAGE.STATUS_RESOLVED },
	{ value: ALERT_STATUS_FILTER.ALL, label: ALERTS_MESSAGE.STATUS_ALL },
];

const KIND_OPTIONS: TSegmentOption<TAlertKindFilter>[] = [
	{ value: ALERT_KIND_FILTER.ALL, label: ALERTS_MESSAGE.KIND_ALL },
	{ value: ALERT_KIND_FILTER.MACHINE, label: ALERTS_MESSAGE.KIND_MACHINE },
	{ value: ALERT_KIND_FILTER.SENSOR, label: ALERTS_MESSAGE.KIND_SENSOR },
];

type TScreenProps = { screen: TAlertsScreen };

const DetailPane: FC<TScreenProps> = (props): ReactElement =>
	props.screen.detail === null ? (
		<p className={styles.placeholder}>{ALERTS_MESSAGE.DETAIL_EMPTY}</p>
	) : (
		<ViewState view={props.screen.detail} label={ALERTS_MESSAGE.TIMELINE}>
			{(alert: TAlert): ReactElement => (
				<AlertDetail alert={alert} acknowledge={props.screen.acknowledge} resolve={props.screen.resolve} />
			)}
		</ViewState>
	);

const Inbox: FC<TScreenProps> = (props): ReactElement => (
	<div className={styles.inbox}>
		<Panel className={styles.listPanel}>
			<ViewState view={props.screen.list} label={ALERTS_MESSAGE.TITLE}>
				{(list: TAlertList): ReactElement =>
					list.items.length === 0 ? (
						<EmptyState title={ALERTS_MESSAGE.EMPTY_TITLE} body={ALERTS_MESSAGE.EMPTY_BODY} />
					) : (
						<AlertTable
							alerts={list.items}
							selectedId={props.screen.selectedId}
							onSelect={props.screen.select}
						/>
					)
				}
			</ViewState>
		</Panel>
		<Panel className={styles.detailPanel}>
			<DetailPane screen={props.screen} />
		</Panel>
	</div>
);

export const AlertsPage: FC = (): ReactElement => {
	const screen = useAlerts();
	return (
		<>
			<PageHeader
				title={ALERTS_MESSAGE.TITLE}
				subtitle={ALERTS_MESSAGE.SUBTITLE}
				aside={
					<a className={ui.button} href={API_PATH.WORK_ORDERS} download>
						{ALERTS_MESSAGE.EXPORT}
					</a>
				}
			/>
			<div className={styles.filters}>
				<Segmented
					label={ALERTS_MESSAGE.STATUS_LABEL}
					value={screen.status}
					options={STATUS_OPTIONS}
					onChange={screen.setStatus}
				/>
				<Segmented
					label={ALERTS_MESSAGE.KIND_LABEL}
					value={screen.kind}
					options={KIND_OPTIONS}
					onChange={screen.setKind}
				/>
			</div>
			<Inbox screen={screen} />
			<Panel
				title={ALERTS_MESSAGE.PRECISION_TITLE}
				subtitle={ALERTS_MESSAGE.PRECISION_SUBTITLE}
				className={styles.precision}
			>
				<ViewState view={screen.precision} label={ALERTS_MESSAGE.PRECISION_TITLE}>
					{(precision: TPrecision): ReactElement =>
						precision.weeks.length === 0 ? (
							<p className={styles.placeholder}>{ALERTS_MESSAGE.PRECISION_EMPTY}</p>
						) : (
							<PrecisionChart weeks={precision.weeks} />
						)
					}
				</ViewState>
			</Panel>
		</>
	);
};
