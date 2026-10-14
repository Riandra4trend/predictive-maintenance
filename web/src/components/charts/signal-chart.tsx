import { A } from "@mobily/ts-belt";
import type { FC, ReactElement } from "react";
import { formatReading } from "../../lib/format";
import { extent, linearScale, nearestIndex, niceTicks, padExtent } from "../../lib/scales";
import type { TSegment } from "../../lib/series";
import { areaPath, linePath } from "../../lib/svg-path";
import { SENSOR_STATUS_LABEL, SIGNAL_LABEL } from "../../messages/domain/message";
import { FORMAT_MESSAGE } from "../../messages/format/message";
import type { TSensorStatus, TSignal } from "../../shared/domain";
import type { TBuckets } from "../../shared/types/asset";
import { PALETTE } from "../../theme/tokens";
import { Crosshair, plotFrame, Shading, ValueAxis } from "./chart-kit";
import styles from "./charts.module.css";
import { useChartWidth } from "./use-chart-width";

type TSignalChartProps = {
	signal: TSignal;
	unit: string;
	buckets: TBuckets;
	from: number;
	to: number;
	stopped: readonly TSegment<string>[];
	issues: readonly TSegment<TSensorStatus>[];
	hoverTime: number | null;
	height?: number;
};

const ISSUE_BAR = 5;

export const SignalChart: FC<TSignalChartProps> = (props): ReactElement => {
	const [ref, width] = useChartWidth<HTMLDivElement>();
	const height = props.height ?? 92;
	const frame = plotFrame(width, height, 40, 4, ISSUE_BAR + 4);
	const range = padExtent(extent([...props.buckets.low, ...props.buckets.high], [0, 1]));
	const x = linearScale([props.from, props.to], [frame.left, frame.right]);
	const y = linearScale(range, [frame.bottom, frame.top]);
	const xs = A.map(props.buckets.t, x);
	const toY = (value: number | null): number | null => (value === null ? null : y(value));
	const hovering = props.hoverTime !== null && props.buckets.t.length > 0;
	const hover = hovering ? nearestIndex(props.buckets.t, props.hoverTime ?? 0) : -1;
	const shown = hover >= 0 ? props.buckets.mean[hover] : A.last(props.buckets.mean);
	const firstIssue = A.head(props.issues);
	return (
		<div ref={ref} className={styles.chart}>
			<div className={styles.title}>
				<span>
					{SIGNAL_LABEL[props.signal]}
					{firstIssue ? `${FORMAT_MESSAGE.SEPARATOR}${SENSOR_STATUS_LABEL[firstIssue.value]}` : null}
				</span>
				<span className={styles.titleValue}>{formatReading(shown ?? null, props.unit)}</span>
			</div>
			<svg width={width} height={height} role="img" aria-label={SIGNAL_LABEL[props.signal]}>
				<Shading frame={frame} x={x} bands={props.stopped} />
				<ValueAxis
					frame={frame}
					y={y}
					ticks={niceTicks(range, 3)}
					digits={range[1] - range[0] > 20 ? 0 : 1}
				/>
				<path
					d={areaPath(xs, A.map(props.buckets.low, toY), A.map(props.buckets.high, toY))}
					className={styles.envelope}
				/>
				<path d={linePath(xs, A.map(props.buckets.mean, toY))} className={styles.line} />
				{A.map(props.issues, (issue: TSegment<TSensorStatus>) => (
					<rect
						key={issue.from}
						className={styles.ribbon}
						x={x(issue.from)}
						y={1}
						width={Math.max(2, x(issue.to) - x(issue.from))}
						height={ISSUE_BAR}
						fill={PALETTE.ADVISORY}
					/>
				))}
				<Crosshair frame={frame} x={hover >= 0 ? (xs[hover] ?? null) : null} />
			</svg>
		</div>
	);
};
