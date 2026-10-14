import { A } from "@mobily/ts-belt";
import type { FC, ReactElement } from "react";
import { PageHeader, Panel } from "../../components/layout";
import { StateBadge } from "../../components/state-badge";
import { EmptyState } from "../../components/states";
import { ViewState } from "../../components/view-state";
import { formatNumber, formatRange } from "../../lib/format";
import { RUL_MESSAGE } from "../../messages/rul/message";
import type { TRulDetail } from "../../shared/types/insight";
import type { TAssetTile } from "../../shared/types/plant";
import styles from "./_components/rul.module.css";
import { RulDetail } from "./_components/rul-detail";
import { type TRulScreen, useRul } from "./_hooks/use-rul";

type TListProps = {
	tiles: readonly TAssetTile[];
	selectedId: string | null;
	onSelect: (assetId: string) => void;
};

const CandidateList: FC<TListProps> = (props): ReactElement =>
	props.tiles.length === 0 ? (
		<EmptyState title={RUL_MESSAGE.LIST_TITLE} body={RUL_MESSAGE.LIST_EMPTY} />
	) : (
		<ul className={styles.list}>
			{A.map(props.tiles, (tile: TAssetTile) => (
				<li key={tile.asset_id}>
					<button
						type="button"
						className={tile.asset_id === props.selectedId ? styles.itemSelected : styles.item}
						aria-pressed={tile.asset_id === props.selectedId}
						onClick={(): void => props.onSelect(tile.asset_id)}
					>
						<span className={styles.itemHead}>
							<span className={styles.itemTag}>{tile.asset_id}</span>
							<StateBadge state={tile.state} />
						</span>
						<span className={styles.itemName}>{tile.name}</span>
						<span className={styles.itemRange}>
							{`${formatRange(tile.rul?.p10, tile.rul?.p90)} ${RUL_MESSAGE.HOURS}`}
						</span>
						<span
							className={styles.itemMedian}
						>{`${RUL_MESSAGE.MEDIAN} ${formatNumber(tile.rul?.p50, 0)} ${RUL_MESSAGE.HOURS}`}</span>
					</button>
				</li>
			))}
		</ul>
	);

type TScreenProps = { screen: TRulScreen };

const DetailPane: FC<TScreenProps> = (props): ReactElement =>
	props.screen.detail === null ? (
		<p className={styles.muted}>{RUL_MESSAGE.SELECT}</p>
	) : (
		<ViewState view={props.screen.detail} label={RUL_MESSAGE.CHART_TITLE}>
			{(detail: TRulDetail): ReactElement => <RulDetail detail={detail} />}
		</ViewState>
	);

export const RulPage: FC = (): ReactElement => {
	const screen = useRul();
	return (
		<>
			<PageHeader title={RUL_MESSAGE.TITLE} subtitle={RUL_MESSAGE.SUBTITLE} />
			<div className={styles.layout}>
				<Panel title={RUL_MESSAGE.LIST_TITLE}>
					<ViewState view={screen.candidates} label={RUL_MESSAGE.LIST_TITLE}>
						{(tiles: readonly TAssetTile[]): ReactElement => (
							<CandidateList tiles={tiles} selectedId={screen.selectedId} onSelect={screen.select} />
						)}
					</ViewState>
				</Panel>
				<Panel title={RUL_MESSAGE.CHART_TITLE} subtitle={RUL_MESSAGE.CHART_SUBTITLE}>
					<DetailPane screen={screen} />
				</Panel>
			</div>
		</>
	);
};
