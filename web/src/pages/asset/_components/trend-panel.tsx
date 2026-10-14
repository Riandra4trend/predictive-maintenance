import { A, D, G } from "@mobily/ts-belt";
import { type FC, type ReactElement, useState } from "react";
import { REGIME_LEGEND } from "../../../components/charts/regime";
import { ScoreChart } from "../../../components/charts/score-chart";
import { Panel } from "../../../components/layout";
import { Legend } from "../../../components/segmented";
import ui from "../../../components/ui.module.css";
import { rankedSignals } from "../../../lib/alert-text";
import { DATE_STYLE, formatIndex, formatWib } from "../../../lib/format";
import { indices } from "../../../lib/scales";
import { ASSET_MESSAGE } from "../../../messages/asset/message";
import { REGIME_LABEL, SIGNAL_LABEL } from "../../../messages/domain/message";
import { FORMAT_MESSAGE } from "../../../messages/format/message";
import type { TSignal } from "../../../shared/domain";
import type { TAlert } from "../../../shared/types/alerts";
import type { TWindowSeries } from "../../../shared/types/asset";
import { PALETTE } from "../../../theme/tokens";
import styles from "./asset.module.css";

type TTrendPanelProps = {
	series: TWindowSeries;
	windowMs: number;
	alerts: TAlert[];
	hoverTime: number | null;
	onHover: (time: number | null) => void;
};

const TABLE_ROWS = 48;
const LEGEND_KEY = { LIMIT: "limit", CLEAR: "clear" } as const;

type TWindowTableProps = { series: TWindowSeries };

const lead = (series: TWindowSeries, index: number): string => {
	const shares = D.map(
		series.contributions ?? {},
		(values: (number | null)[]): number => values[index] ?? 0,
	) as Partial<Record<TSignal, number>>;
	const top = A.head(rankedSignals(shares));
	return G.isNotNullable(top) && (shares[top] ?? 0) > 0 ? SIGNAL_LABEL[top] : FORMAT_MESSAGE.DASH;
};

const WindowTable: FC<TWindowTableProps> = (props): ReactElement => {
	const all = indices(props.series.start.length);
	const rows = A.reverse(A.sliceToEnd(all, Math.max(0, all.length - TABLE_ROWS)));
	return (
		<div className={styles.tableWrap}>
			<table className={styles.table}>
				<thead>
					<tr>
						<th>{ASSET_MESSAGE.TABLE_TIME}</th>
						<th>{ASSET_MESSAGE.TABLE_REGIME}</th>
						<th>{ASSET_MESSAGE.TABLE_INDEX}</th>
						<th>{ASSET_MESSAGE.TABLE_LEAD}</th>
					</tr>
				</thead>
				<tbody>
					{A.map(rows, (index: number) => (
						<tr key={props.series.start[index]}>
							<td>{formatWib(props.series.start[index] ?? 0, DATE_STYLE.DATETIME)}</td>
							<td>{REGIME_LABEL[props.series.regime?.[index] ?? ""] ?? ""}</td>
							<td>{formatIndex(props.series.anomaly_index?.[index])}</td>
							<td>{lead(props.series, index)}</td>
						</tr>
					))}
				</tbody>
			</table>
		</div>
	);
};

export const TrendPanel: FC<TTrendPanelProps> = (props): ReactElement => {
	const [table, setTable] = useState<boolean>(false);
	return (
		<Panel
			title={ASSET_MESSAGE.SCORE_TITLE}
			subtitle={ASSET_MESSAGE.SCORE_SUBTITLE}
			actions={
				<button type="button" className={ui.button} onClick={(): void => setTable(!table)}>
					{table ? ASSET_MESSAGE.CHART_VIEW : ASSET_MESSAGE.TABLE_VIEW}
				</button>
			}
		>
			{table ? (
				<WindowTable series={props.series} />
			) : (
				<ScoreChart
					series={props.series}
					windowMs={props.windowMs}
					alerts={props.alerts}
					hoverTime={props.hoverTime}
					onHover={props.onHover}
				/>
			)}
			<div className={styles.legendRow}>
				<Legend
					items={[
						{ key: LEGEND_KEY.LIMIT, label: ASSET_MESSAGE.LIMIT, swatch: PALETTE.INK, line: true },
						{ key: LEGEND_KEY.CLEAR, label: ASSET_MESSAGE.CLEAR, swatch: PALETTE.MUTED, line: true },
						...REGIME_LEGEND,
					]}
				/>
			</div>
		</Panel>
	);
};
