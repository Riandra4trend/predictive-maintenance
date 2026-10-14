import { A, D, G } from "@mobily/ts-belt";
import type { FC, ReactElement } from "react";
import { PageHeader, Panel } from "../../components/layout";
import { ViewState } from "../../components/view-state";
import { CONDITION_LABEL, REPORT_MESSAGE } from "../../messages/report/message";
import type { TReport } from "../../shared/types/insight";
import styles from "./_components/report.module.css";
import { DetectionSection, RulSection, SensorSection } from "./_components/report-sections";
import { useReport } from "./_hooks/use-report";

const TARGET_KEY = "target_false_alerts_per_asset_day";
const LIST_JOIN = ", ";

const conditionText = (value: string | number | number[]): string =>
	G.isArray(value) ? A.join(A.map(value, String), LIST_JOIN) : String(value);

type TReportBodyProps = { report: TReport };

const ReportBody: FC<TReportBodyProps> = (props): ReactElement => {
	const target = Number(props.report.conditions[TARGET_KEY] ?? 0);
	return (
		<div className={styles.layout}>
			<DetectionSection detection={props.report.detection} target={target} />
			<SensorSection detection={props.report.detection} />
			<RulSection rul={props.report.remaining_life} />
			<Panel title={REPORT_MESSAGE.CONDITIONS}>
				<dl className={styles.conditions}>
					{A.map(
						D.toPairs(props.report.conditions),
						([key, value]: readonly [string, string | number | number[]]) => (
							<div key={key} className={styles.condition}>
								<dt>{CONDITION_LABEL[key] ?? key}</dt>
								<dd>{conditionText(value)}</dd>
							</div>
						),
					)}
					<div className={styles.condition}>
						<dt>{REPORT_MESSAGE.GENERATED}</dt>
						<dd>{props.report.generated_at}</dd>
					</div>
				</dl>
			</Panel>
		</div>
	);
};

export const ReportPage: FC = (): ReactElement => {
	const view = useReport();
	return (
		<>
			<PageHeader
				title={REPORT_MESSAGE.TITLE}
				subtitle={REPORT_MESSAGE.SUBTITLE}
				aside={<span className={styles.badge}>{REPORT_MESSAGE.BADGE}</span>}
			/>
			<ViewState view={view} label={REPORT_MESSAGE.TITLE} lines={10}>
				{(report: TReport): ReactElement => <ReportBody report={report} />}
			</ViewState>
		</>
	);
};
