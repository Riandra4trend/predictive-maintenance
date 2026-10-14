import { A } from "@mobily/ts-belt";
import type { FC, ReactElement } from "react";
import { Link } from "react-router-dom";
import { Panel } from "../../../components/layout";
import { StateBadge } from "../../../components/state-badge";
import { alertTitle } from "../../../lib/alert-text";
import { DATE_STYLE, formatNumber, formatRange, formatWib } from "../../../lib/format";
import { severityState } from "../../../lib/tone";
import { ASSET_MESSAGE } from "../../../messages/asset/message";
import { RUL_STATUS_LABEL, WORKFLOW_LABEL } from "../../../messages/domain/message";
import { FORMAT_MESSAGE } from "../../../messages/format/message";
import { RUL_MESSAGE } from "../../../messages/rul/message";
import { ALERT_STATUS_FILTER, RUL_STATUS } from "../../../shared/domain";
import { ROUTE, SEARCH, withQuery } from "../../../shared/paths";
import type { TAlert } from "../../../shared/types/alerts";
import type { TRulBrief } from "../../../shared/types/asset";
import styles from "./asset.module.css";

type TAssetAlertsProps = { alerts: TAlert[] };

export const AssetAlerts: FC<TAssetAlertsProps> = (props): ReactElement => (
	<Panel title={ASSET_MESSAGE.ALERTS_TITLE}>
		{props.alerts.length === 0 ? (
			<p className={styles.note}>{ASSET_MESSAGE.ALERTS_EMPTY}</p>
		) : (
			<ul className={styles.alertList}>
				{A.map(props.alerts, (alert: TAlert) => (
					<li key={alert.alert_id}>
						<Link
							to={withQuery(ROUTE.ALERTS, {
								[SEARCH.ALERT]: alert.alert_id,
								[SEARCH.STATUS]: ALERT_STATUS_FILTER.ALL,
							})}
							className={styles.alertItem}
						>
							<StateBadge state={severityState(alert.severity)} />
							<span className={styles.alertText}>
								<span className={styles.alertTitle}>{alertTitle(alert)}</span>
								<span className={styles.alertMeta}>
									{`${formatWib(alert.opened_at, DATE_STYLE.DATETIME)}${FORMAT_MESSAGE.SEPARATOR}${WORKFLOW_LABEL[alert.workflow]}`}
								</span>
							</span>
						</Link>
					</li>
				))}
			</ul>
		)}
	</Panel>
);

type TRulSummaryProps = { assetId: string; rul: TRulBrief | null };

export const RulSummary: FC<TRulSummaryProps> = (props): ReactElement => {
	const rul = props.rul;
	const ready = rul !== null && rul.status === RUL_STATUS.OK;
	const calendar = ready && rul.duty_fraction > 0 ? (rul.p50 ?? 0) / rul.duty_fraction : null;
	return (
		<Panel title={ASSET_MESSAGE.RUL_TITLE}>
			{ready ? (
				<div className={styles.rul}>
					<span className={styles.rulRange}>
						{formatRange(rul.p10, rul.p90)} {RUL_MESSAGE.RUNNING_HOURS}
					</span>
					<span className={styles.note}>
						{RUL_MESSAGE.MEDIAN} {formatNumber(rul.p50, 0)} {RUL_MESSAGE.HOURS}
					</span>
					{calendar !== null ? (
						<span className={styles.note}>
							{RUL_MESSAGE.CALENDAR} {formatNumber(calendar / 24, 1)} {RUL_MESSAGE.DAYS}
						</span>
					) : null}
				</div>
			) : (
				<p className={styles.note}>{RUL_STATUS_LABEL[rul?.status ?? RUL_STATUS.UNAVAILABLE]}</p>
			)}
			<Link className={styles.more} to={withQuery(ROUTE.RUL, { [SEARCH.ASSET]: props.assetId })}>
				{ASSET_MESSAGE.RUL_OPEN}
			</Link>
		</Panel>
	);
};
