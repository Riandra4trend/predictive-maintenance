import { A } from "@mobily/ts-belt";
import type { FC, ReactElement } from "react";
import { indices, linearScale } from "../../lib/scales";
import { clampIndex } from "../../lib/series";
import { linePath } from "../../lib/svg-path";
import { ALERT_LIMIT } from "../../shared/domain";
import { PALETTE } from "../../theme/tokens";
import styles from "./charts.module.css";
import { useChartWidth } from "./use-chart-width";

type TSparklineProps = { values: (number | null)[]; label: string; accent: string; height?: number };

const CEILING = 3;
const FLOOR = -0.25;

const lastFinite = (values: readonly (number | null)[]): number => {
	const fromEnd = A.getIndexBy(A.reverse(values), (value: number | null): boolean => value !== null) ?? -1;
	return fromEnd >= 0 ? values.length - 1 - fromEnd : -1;
};

export const Sparkline: FC<TSparklineProps> = (props): ReactElement => {
	const [ref, width] = useChartWidth<HTMLDivElement>();
	const height = props.height ?? 34;
	const x = linearScale([0, Math.max(1, props.values.length - 1)], [2, width - 4]);
	const y = linearScale([FLOOR, CEILING], [height - 2, 3]);
	const xs = A.map(indices(props.values.length), x);
	const clipped = A.map(props.values, (value: number | null): number | null => clampIndex(value, CEILING));
	const above = A.map(clipped, (value: number | null): number | null =>
		value !== null && value >= ALERT_LIMIT ? value : null,
	);
	const toY = (value: number | null): number | null => (value === null ? null : y(value));
	const last = lastFinite(clipped);
	const lastValue = clipped[last] ?? 0;
	return (
		<div ref={ref} className={styles.chart}>
			<svg width={width} height={height} role="img" aria-label={props.label}>
				<rect
					x={0}
					y={y(ALERT_LIMIT)}
					width={width}
					height={y(FLOOR) - y(ALERT_LIMIT)}
					className={styles.normalBand}
				/>
				<line
					x1={0}
					x2={width}
					y1={y(ALERT_LIMIT)}
					y2={y(ALERT_LIMIT)}
					stroke={PALETTE.LINE_STRONG}
					strokeWidth={1}
				/>
				<path d={linePath(xs, A.map(clipped, toY))} className={styles.line} />
				<path
					d={linePath(xs, A.map(above, toY))}
					fill="none"
					stroke={props.accent}
					strokeWidth={2.4}
					strokeLinecap="round"
				/>
				{last >= 0 ? (
					<circle
						cx={xs[last]}
						cy={y(lastValue)}
						r={3}
						fill={lastValue >= ALERT_LIMIT ? props.accent : PALETTE.INK}
						stroke={PALETTE.SURFACE}
						strokeWidth={1.5}
					/>
				) : null}
			</svg>
		</div>
	);
};
