import { A } from "@mobily/ts-belt";
import type { FC, ReactElement } from "react";
import { formatNumber } from "../../lib/format";
import { extent, linearScale, niceTicks, padExtent } from "../../lib/scales";
import { areaPath, linePath } from "../../lib/svg-path";
import { RUL_MESSAGE } from "../../messages/rul/message";
import type {
	TRulBandPoint,
	TRulDetail,
	TRulHistogramBin,
	TRulHistoryPoint,
} from "../../shared/types/insight";
import { PALETTE } from "../../theme/tokens";
import { plotFrame, ValueAxis } from "./chart-kit";
import styles from "./charts.module.css";
import { useChartWidth } from "./use-chart-width";

type TRulChartProps = { detail: TRulDetail; unitLabel: string; height?: number };

const STRIP = 34;

export const RulChart: FC<TRulChartProps> = (props): ReactElement => {
	const [ref, width] = useChartWidth<HTMLDivElement>();
	const height = props.height ?? 320;
	const history = props.detail.history ?? [];
	const band = props.detail.band ?? [];
	const bins = props.detail.histogram ?? [];
	const limit = props.detail.limit ?? 0;
	const now = A.last(history)?.[1] ?? 0;
	const frame = plotFrame(width, height, 44, 22 + STRIP, 10, 16);
	const hours = [
		...A.map(history, (p: TRulHistoryPoint): number => p[1]),
		...A.map(band, (p: TRulBandPoint): number => now + p[0]),
		...A.map(bins, (b: TRulHistogramBin): number => now + b[1]),
	];
	const xRange = extent(hours, [0, 1]);
	const values = [
		...A.map(history, (p: TRulHistoryPoint): number => p[2]),
		...A.map(band, (p: TRulBandPoint): number => p[3]),
		limit,
	];
	const yRange = padExtent([Math.min(...values, props.detail.baseline ?? 0), Math.max(...values)], 0.06);
	const x = linearScale(xRange, [frame.left, frame.right]);
	const y = linearScale(yRange, [frame.bottom, frame.top]);
	const bandXs = A.map(band, (p: TRulBandPoint): number => x(now + p[0]));
	const tallest = Math.max(1, ...A.map(bins, (b: TRulHistogramBin): number => b[2]));
	const stripTop = frame.bottom + 4;
	return (
		<div ref={ref} className={styles.chart}>
			<svg width={width} height={height} role="img" aria-label={RUL_MESSAGE.CHART_TITLE}>
				<ValueAxis frame={frame} y={y} ticks={niceTicks(yRange, 4)} digits={1} unit={props.unitLabel} />
				<path
					d={areaPath(
						bandXs,
						A.map(band, (p: TRulBandPoint): number => y(p[1])),
						A.map(band, (p: TRulBandPoint): number => y(p[3])),
					)}
					className={styles.envelope}
				/>
				<path
					d={linePath(
						bandXs,
						A.map(band, (p: TRulBandPoint): number => y(p[2])),
					)}
					fill="none"
					stroke={PALETTE.INK}
					strokeWidth={1.5}
					strokeDasharray="5 4"
				/>
				{A.map(history, (p: TRulHistoryPoint) => (
					<circle
						key={p[0]}
						cx={x(p[1])}
						cy={y(p[2])}
						r={1.8}
						fill={p[1] < 0 ? PALETTE.MUTED : PALETTE.INK}
					/>
				))}
				<line className={styles.limit} x1={frame.left} x2={frame.right} y1={y(limit)} y2={y(limit)} />
				<text className={styles.labelStrong} x={x(now) + 6} y={y(limit) - 5}>
					{`${RUL_MESSAGE.LIMIT} ${formatNumber(limit, 1)} ${props.unitLabel}`}
				</text>
				<line className={styles.clear} x1={x(0)} x2={x(0)} y1={frame.top} y2={frame.bottom} />
				<text className={styles.label} x={x(0) + 4} y={frame.bottom - 6}>
					{RUL_MESSAGE.ONSET}
				</text>
				<line
					stroke={PALETTE.INK}
					strokeWidth={1}
					x1={x(now)}
					x2={x(now)}
					y1={frame.top}
					y2={stripTop + STRIP}
				/>
				<text className={styles.labelStrong} x={x(now) + 4} y={frame.top + 10}>
					{RUL_MESSAGE.NOW}
				</text>
				{A.map(bins, (bin: TRulHistogramBin) => {
					const left = x(now + bin[0]);
					const barHeight = (bin[2] / tallest) * (STRIP - 4);
					return (
						<rect
							key={bin[0]}
							x={left}
							y={stripTop + STRIP - barHeight}
							width={Math.max(1, x(now + bin[1]) - left - 1)}
							height={barHeight}
							rx={1}
							fill={PALETTE.WARNING}
						/>
					);
				})}
				<line
					className={styles.ribbon}
					stroke={PALETTE.LINE_STRONG}
					x1={frame.left}
					x2={frame.right}
					y1={stripTop + STRIP}
					y2={stripTop + STRIP}
				/>
				{A.map(niceTicks(xRange, 6), (tick: number) => (
					<text key={tick} className={styles.label} x={x(tick)} y={height - 6} textAnchor="middle">
						{formatNumber(tick, 0)}
					</text>
				))}
			</svg>
		</div>
	);
};
