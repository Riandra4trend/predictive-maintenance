import { A, D } from "@mobily/ts-belt";
import type { FC, ReactElement } from "react";
import { DATE_STYLE, formatIndex, formatWib } from "../../lib/format";
import { linearScale, niceTicks, timeTicks } from "../../lib/scales";
import { segments, type TSegment } from "../../lib/series";
import { linePath } from "../../lib/svg-path";
import { severityState, stateShape } from "../../lib/tone";
import { ASSET_MESSAGE } from "../../messages/asset/message";
import { REGIME_LABEL, SIGNAL_LABEL } from "../../messages/domain/message";
import { ALERT_LIMIT, CLEAR_LEVEL, REGIME, type TSignal } from "../../shared/domain";
import type { TAlert } from "../../shared/types/alerts";
import type { TWindowSeries } from "../../shared/types/asset";
import { PALETTE } from "../../theme/tokens";
import { StateIcon } from "../state-icon";
import { Crosshair, HoverLayer, plotFrame, Shading, TimeAxis, Tooltip, ValueAxis } from "./chart-kit";
import styles from "./charts.module.css";
import { regimeFill } from "./regime";
import { useChartWidth } from "./use-chart-width";

type TScoreChartProps = {
	series: TWindowSeries;
	windowMs: number;
	alerts: TAlert[];
	hoverTime: number | null;
	onHover: (time: number | null) => void;
	height?: number;
};

const RIBBON = 8;
const DAY_MS = 86_400_000;

const leading = (series: TWindowSeries, index: number): TSignal | null => {
	const shares = series.contributions;
	if (!shares) {
		return null;
	}
	const ranked = A.sortBy(
		A.filter(D.keys(shares) as TSignal[], (name: TSignal): boolean => (shares[name][index] ?? 0) > 0),
		(name: TSignal): number => -(shares[name][index] ?? 0),
	);
	return A.head(ranked) ?? null;
};

export const ScoreChart: FC<TScoreChartProps> = (props): ReactElement => {
	const [ref, width] = useChartWidth<HTMLDivElement>();
	const height = props.height ?? 230;
	const frame = plotFrame(width, height, 40, 22 + RIBBON + 6, 16);
	const values = props.series.anomaly_index ?? [];
	const peak = Math.max(ALERT_LIMIT * 2, ...A.map(values, (v: number | null): number => v ?? 0));
	const ceiling = Math.min(8, Math.ceil(peak));
	const clipped = A.map(values, (v: number | null): number | null =>
		v === null ? null : Math.min(v, ceiling),
	);
	const x = linearScale([props.series.from, props.series.to], [frame.left, frame.right]);
	const y = linearScale([-0.4, ceiling], [frame.bottom, frame.top]);
	const xs = A.map(props.series.start, (start: number): number => x(start + props.windowMs / 2));
	const toY = (v: number | null): number | null => (v === null ? null : y(v));
	const warning = A.map(clipped, (v: number | null): number | null =>
		v !== null && v >= ALERT_LIMIT ? v : null,
	);
	const alarm = A.map(clipped, (v: number | null): number | null =>
		v !== null && v >= ALERT_LIMIT * 2 ? v : null,
	);
	const regimes = segments(props.series.start, props.series.regime ?? [], props.windowMs);
	const stopped = A.filter(regimes, (s: TSegment<string>): boolean => s.value === REGIME.STOPPED);
	const hover =
		props.hoverTime === null
			? -1
			: (A.getIndexBy(props.series.start, (s: number): boolean => s === props.hoverTime) ?? -1);
	const lead = hover >= 0 ? leading(props.series, hover) : null;
	const daily = props.series.to - props.series.from > 3 * DAY_MS;
	return (
		<div ref={ref} className={styles.chart}>
			<svg width={width} height={height} role="img" aria-label={ASSET_MESSAGE.SCORE_TITLE}>
				<Shading frame={frame} x={x} bands={stopped} />
				<rect
					x={frame.left}
					y={y(ALERT_LIMIT)}
					width={frame.right - frame.left}
					height={y(0) - y(ALERT_LIMIT)}
					className={styles.normalBand}
				/>
				<ValueAxis frame={frame} y={y} ticks={niceTicks([0, ceiling], 4)} digits={0} />
				<line
					className={styles.clear}
					x1={frame.left}
					x2={frame.right}
					y1={y(CLEAR_LEVEL)}
					y2={y(CLEAR_LEVEL)}
				/>
				<line
					className={styles.limit}
					x1={frame.left}
					x2={frame.right}
					y1={y(ALERT_LIMIT)}
					y2={y(ALERT_LIMIT)}
				/>
				<path d={linePath(xs, A.map(clipped, toY))} className={styles.line} />
				<path
					d={linePath(xs, A.map(warning, toY))}
					fill="none"
					stroke={PALETTE.WARNING}
					strokeWidth={2.5}
					strokeLinecap="round"
				/>
				<path
					d={linePath(xs, A.map(alarm, toY))}
					fill="none"
					stroke={PALETTE.ALARM}
					strokeWidth={2.5}
					strokeLinecap="round"
				/>
				{A.map(regimes, (segment: TSegment<string>) => (
					<rect
						key={segment.from}
						className={styles.ribbon}
						x={x(segment.from)}
						y={frame.bottom + 4}
						width={Math.max(1, x(segment.to) - x(segment.from))}
						height={RIBBON}
						fill={regimeFill(segment.value)}
					/>
				))}
				<TimeAxis
					frame={{ ...frame, bottom: frame.bottom + RIBBON + 6 }}
					x={x}
					ticks={timeTicks([props.series.from, props.series.to])}
					daily={daily}
				/>
				{A.map(props.alerts, (alert: TAlert) => (
					<g key={alert.alert_id} transform={`translate(${x(alert.opened_at) - 6}, 0)`}>
						<StateIcon shape={stateShape(severityState(alert.severity))} size={12} />
					</g>
				))}
				<Crosshair frame={frame} x={hover >= 0 ? (xs[hover] ?? null) : null} />
				<HoverLayer
					frame={frame}
					positions={xs}
					label={ASSET_MESSAGE.SCORE_TITLE}
					onHover={(index: number | null): void =>
						props.onHover(index === null ? null : (props.series.start[index] ?? null))
					}
				/>
			</svg>
			{hover >= 0 ? (
				<Tooltip left={xs[hover] ?? 0} width={width}>
					<span className={styles.tooltipTime}>
						{formatWib(props.series.start[hover] ?? 0, DATE_STYLE.DATETIME)}
					</span>
					<span className={styles.tooltipRow}>
						<span>{ASSET_MESSAGE.TABLE_INDEX}</span>
						<span className={styles.tooltipValue}>{formatIndex(values[hover])}</span>
					</span>
					<span className={styles.tooltipRow}>
						<span>{ASSET_MESSAGE.TABLE_REGIME}</span>
						<span className={styles.tooltipValue}>
							{REGIME_LABEL[props.series.regime?.[hover] ?? ""] ?? ""}
						</span>
					</span>
					{lead ? (
						<span className={styles.tooltipRow}>
							<span>{ASSET_MESSAGE.TABLE_LEAD}</span>
							<span className={styles.tooltipValue}>{SIGNAL_LABEL[lead]}</span>
						</span>
					) : null}
				</Tooltip>
			) : null}
		</div>
	);
};
