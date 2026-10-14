import { A } from "@mobily/ts-belt";
import type { FC, ReactElement } from "react";
import { SignalChart } from "../../../components/charts/signal-chart";
import { Panel } from "../../../components/layout";
import { issueSegments, segments, type TSegment } from "../../../lib/series";
import { ASSET_MESSAGE } from "../../../messages/asset/message";
import { REGIME, SIGNALS, type TSignal } from "../../../shared/domain";
import type { TSignalSeries, TWindowSeries } from "../../../shared/types/asset";
import styles from "./asset.module.css";

type TSignalsPanelProps = {
	signals: TSignalSeries;
	windows: TWindowSeries;
	windowMs: number;
	hoverTime: number | null;
};

export const SignalsPanel: FC<TSignalsPanelProps> = (props): ReactElement => {
	const regimes = segments(props.windows.start, props.windows.regime ?? [], props.windowMs);
	const stopped = A.filter(regimes, (segment: TSegment<string>): boolean => segment.value === REGIME.STOPPED);
	return (
		<Panel title={ASSET_MESSAGE.SIGNALS_TITLE} subtitle={ASSET_MESSAGE.SIGNALS_SUBTITLE}>
			<div className={styles.multiples}>
				{A.map(SIGNALS, (signal: TSignal) => (
					<SignalChart
						key={signal}
						signal={signal}
						unit={props.signals.units[signal]}
						buckets={props.signals.signals[signal]}
						from={props.signals.from}
						to={props.signals.to}
						stopped={stopped}
						issues={issueSegments(props.windows.start, props.windows.status?.[signal] ?? [], props.windowMs)}
						hoverTime={props.hoverTime}
					/>
				))}
			</div>
		</Panel>
	);
};
