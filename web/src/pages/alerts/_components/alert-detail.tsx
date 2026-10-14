import { A, D } from "@mobily/ts-belt";
import type { UseMutationResult } from "@tanstack/react-query";
import type { FC, ReactElement } from "react";
import { Link } from "react-router-dom";
import { ContributionBars, type TShare } from "../../../components/charts/bars";
import { StateBadge } from "../../../components/state-badge";
import ui from "../../../components/ui.module.css";
import { alertTitle } from "../../../lib/alert-text";
import { DATE_STYLE, formatIndex, formatNumber, formatWib } from "../../../lib/format";
import { severityState } from "../../../lib/tone";
import { ALERTS_MESSAGE } from "../../../messages/alerts/message";
import { TEAM_LABEL, VERDICT_LABEL } from "../../../messages/domain/message";
import { ALERT_KIND, type TSignal, WORKFLOW } from "../../../shared/domain";
import { assetRoute } from "../../../shared/paths";
import type { TAcknowledgeInput, TAlert, TAlertEvent, TResolveInput } from "../../../shared/types/alerts";
import styles from "./alerts.module.css";
import { eventLabel } from "./event-label";
import { ResolveForm } from "./resolve-form";

type TAlertDetailProps = {
	alert: TAlert;
	acknowledge: UseMutationResult<TAlert, Error, TAcknowledgeInput>;
	resolve: UseMutationResult<TAlert, Error, TResolveInput>;
};

type TFactProps = { label: string; value: string };

const Fact: FC<TFactProps> = (props): ReactElement => (
	<span className={styles.fact}>
		<span className={styles.factLabel}>{props.label}</span>
		<span className={styles.factValue}>{props.value}</span>
	</span>
);

const shares = (alert: TAlert): readonly TShare[] =>
	A.map(
		D.keys(alert.contributions) as TSignal[],
		(signal: TSignal): TShare => ({
			signal,
			share: alert.contributions[signal] ?? 0,
		}),
	);

type TVerdictProps = { alert: TAlert };

const VerdictNote: FC<TVerdictProps> = (props): ReactElement => (
	<div className={styles.verdict}>
		<strong>{props.alert.verdict ? VERDICT_LABEL[props.alert.verdict] : null}</strong>
		{props.alert.finding ? <span>{props.alert.finding}</span> : null}
		<span className={styles.factLabel}>
			{ALERTS_MESSAGE.RESOLVED_BY} {props.alert.resolved_by}
		</span>
	</div>
);

export const AlertDetail: FC<TAlertDetailProps> = (props): ReactElement => {
	const alert = props.alert;
	return (
		<div className={styles.detail}>
			<div className={styles.detailHead}>
				<StateBadge state={severityState(alert.severity)} />
				<span className={styles.detailId}>{alert.alert_id}</span>
			</div>
			<h2 className={styles.detailTitle}>{alertTitle(alert)}</h2>
			<div className={styles.facts}>
				<Link to={assetRoute(alert.asset_id)} className={styles.assetLink}>
					{ALERTS_MESSAGE.OPEN_ASSET} {alert.asset_id}
				</Link>
				<Fact label={ALERTS_MESSAGE.COLUMN_TEAM} value={TEAM_LABEL[alert.route]} />
				{alert.kind === ALERT_KIND.MACHINE ? (
					<Fact label={ALERTS_MESSAGE.PEAK} value={formatIndex(alert.peak_index)} />
				) : null}
				<Fact label={ALERTS_MESSAGE.WINDOWS} value={String(alert.window_count)} />
				{alert.rul_p10_hours !== null ? (
					<Fact
						label={ALERTS_MESSAGE.RUL_HINT}
						value={`${formatNumber(alert.rul_p10_hours, 0)} ${ALERTS_MESSAGE.RUL_UNIT}`}
					/>
				) : null}
			</div>
			{alert.kind === ALERT_KIND.MACHINE && D.keys(alert.contributions).length > 0 ? (
				<section className={styles.section}>
					<h3 className={styles.sectionTitle}>{ALERTS_MESSAGE.EVIDENCE}</h3>
					<ContributionBars shares={shares(alert)} label={ALERTS_MESSAGE.EVIDENCE} />
				</section>
			) : null}
			<section className={styles.section}>
				<h3 className={styles.sectionTitle}>{ALERTS_MESSAGE.TIMELINE}</h3>
				<ol className={styles.timeline}>
					{A.map(alert.events ?? [], (event: TAlertEvent) => (
						<li key={`${event.at}${event.event}`}>
							<span className={styles.eventTime}>{formatWib(event.at, DATE_STYLE.DATETIME)}</span>
							<span>{eventLabel(event)}</span>
						</li>
					))}
				</ol>
			</section>
			{alert.workflow === WORKFLOW.RESOLVED ? (
				<VerdictNote alert={alert} />
			) : (
				<>
					{alert.workflow === WORKFLOW.NEW ? (
						<button
							type="button"
							className={ui.button}
							disabled={props.acknowledge.isPending}
							onClick={(): void => props.acknowledge.mutate({ by: ALERTS_MESSAGE.ACK_DEFAULT_BY })}
						>
							{ALERTS_MESSAGE.ACK}
						</button>
					) : null}
					<ResolveForm key={alert.alert_id} alert={alert} resolve={props.resolve} />
				</>
			)}
		</div>
	);
};
