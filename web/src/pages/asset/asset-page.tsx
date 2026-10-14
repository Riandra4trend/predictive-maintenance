import type { FC, ReactElement } from "react";
import { usePlant } from "../../app/_hooks/use-plant";
import { Panel } from "../../components/layout";
import { LoadingBlock } from "../../components/states";
import { ViewState } from "../../components/view-state";
import { windowWidthMs } from "../../lib/series";
import { ASSET_MESSAGE } from "../../messages/asset/message";
import type { TAssetDetail, TSignalSeries, TWindowSeries } from "../../shared/types/asset";
import styles from "./_components/asset.module.css";
import { AssetHeader } from "./_components/asset-header";
import { AssetAlerts, RulSummary } from "./_components/asset-side";
import { ExplainPanel, SensorTable } from "./_components/explain-panel";
import { ModelCardPanel } from "./_components/model-card";
import { SignalsPanel } from "./_components/signals-panel";
import { TrendPanel } from "./_components/trend-panel";
import { type TAssetScreen, useAsset } from "./_hooks/use-asset";

const DEFAULT_WINDOW_MINUTES = 30;

type TBodyProps = { screen: TAssetScreen; detail: TAssetDetail; windowMs: number };

const Body: FC<TBodyProps> = (props): ReactElement => (
	<div className={styles.layout}>
		<div className={styles.mainColumn}>
			<ViewState view={props.screen.windows} label={ASSET_MESSAGE.SCORE_TITLE}>
				{(series: TWindowSeries): ReactElement => (
					<>
						<TrendPanel
							series={series}
							windowMs={props.windowMs}
							alerts={props.detail.alerts}
							hoverTime={props.screen.hoverTime}
							onHover={props.screen.setHoverTime}
						/>
						<ViewState view={props.screen.signals} label={ASSET_MESSAGE.SIGNALS_TITLE}>
							{(signals: TSignalSeries): ReactElement => (
								<SignalsPanel
									signals={signals}
									windows={series}
									windowMs={props.windowMs}
									hoverTime={props.screen.hoverTime}
								/>
							)}
						</ViewState>
					</>
				)}
			</ViewState>
		</div>
		<div className={styles.sideColumn}>
			<ExplainPanel latest={props.detail.latest} />
			<RulSummary assetId={props.detail.asset.asset_id} rul={props.detail.rul} />
			<SensorTable latest={props.detail.latest} units={props.detail.asset.units} />
			<AssetAlerts alerts={props.detail.alerts} />
			<ModelCardPanel model={props.detail.model} retrain={props.screen.retrain} />
		</div>
	</div>
);

export const AssetPage: FC = (): ReactElement => {
	const screen = useAsset();
	const plant = usePlant();
	const windowMs = windowWidthMs(plant.data?.window_minutes ?? DEFAULT_WINDOW_MINUTES);
	return (
		<ViewState view={screen.detail} label={ASSET_MESSAGE.SCORE_TITLE}>
			{(detail: TAssetDetail): ReactElement => (
				<>
					<AssetHeader detail={detail} hours={screen.hours} onHours={screen.setHours} />
					{plant.isPending ? (
						<Panel>
							<LoadingBlock label={ASSET_MESSAGE.SCORE_TITLE} />
						</Panel>
					) : (
						<Body screen={screen} detail={detail} windowMs={windowMs} />
					)}
				</>
			)}
		</ViewState>
	);
};
