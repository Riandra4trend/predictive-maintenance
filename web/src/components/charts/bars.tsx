import { A } from "@mobily/ts-belt";
import type { FC, ReactElement } from "react";
import { DATE_STYLE, formatPercent, formatWib } from "../../lib/format";
import { ALERTS_MESSAGE } from "../../messages/alerts/message";
import { SIGNAL_LABEL } from "../../messages/domain/message";
import { REPORT_MESSAGE } from "../../messages/report/message";
import type { TSignal } from "../../shared/domain";
import type { TPrecisionWeek } from "../../shared/types/alerts";
import styles from "./bars.module.css";

export type TShare = { signal: TSignal; share: number };

type TContributionBarsProps = { shares: readonly TShare[]; label: string };

export const ContributionBars: FC<TContributionBarsProps> = (props): ReactElement => {
	const ranked = A.sortBy(props.shares, (row: TShare): number => -row.share);
	return (
		<ul className={styles.bars} aria-label={props.label}>
			{A.mapWithIndex(ranked, (index: number, row: TShare) => (
				<li key={row.signal} className={styles.row}>
					<span className={styles.name}>{SIGNAL_LABEL[row.signal]}</span>
					<span className={styles.track}>
						<span
							className={index === 0 ? styles.fillLead : styles.fill}
							style={{ width: `${Math.max(1, row.share * 100)}%` }}
						/>
					</span>
					<span className={styles.value}>{formatPercent(row.share)}</span>
				</li>
			))}
		</ul>
	);
};

type TPrecisionChartProps = { weeks: TPrecisionWeek[] };

export const PrecisionChart: FC<TPrecisionChartProps> = (props): ReactElement => (
	<ol className={styles.columns} aria-label={ALERTS_MESSAGE.PRECISION_TITLE}>
		{A.map(props.weeks, (week: TPrecisionWeek) => {
			const resolved = week.confirmed + week.false_alarm + week.sensor_fault;
			return (
				<li key={week.week_start} className={styles.column}>
					<span className={styles.columnValue}>{formatPercent(week.precision)}</span>
					<span className={styles.columnTrack}>
						<span
							className={styles.columnFill}
							style={{ height: `${Math.max(2, (week.precision ?? 0) * 100)}%` }}
						/>
					</span>
					<span className={styles.columnCount}>
						{`${week.confirmed} ${REPORT_MESSAGE.OF} ${resolved}`}
						{week.unresolved ? ` + ${week.unresolved} ${ALERTS_MESSAGE.UNRESOLVED}` : ""}
					</span>
					<span className={styles.columnLabel}>{formatWib(week.week_start, DATE_STYLE.DATE)}</span>
				</li>
			);
		})}
	</ol>
);
