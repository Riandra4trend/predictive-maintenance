import { A } from "@mobily/ts-belt";
import type { UseMutationResult } from "@tanstack/react-query";
import type { FC, ReactElement } from "react";
import { Panel } from "../../../components/layout";
import ui from "../../../components/ui.module.css";
import { DATE_STYLE, formatNumber, formatPercent, formatWib } from "../../../lib/format";
import { ASSET_MESSAGE } from "../../../messages/asset/message";
import { REGIME_LABEL } from "../../../messages/domain/message";
import { FORMAT_MESSAGE } from "../../../messages/format/message";
import type { TBand, TModelCard } from "../../../shared/types/asset";
import type { TRetrainOutcome } from "../_hooks/use-asset";
import styles from "./asset.module.css";

type TModelCardProps = { model: TModelCard; retrain: UseMutationResult<TRetrainOutcome, Error, void> };

export const ModelCardPanel: FC<TModelCardProps> = (props): ReactElement => {
	const model = props.model;
	const trained = `${formatWib(model.trained_from * 1000, DATE_STYLE.DATE)} ${FORMAT_MESSAGE.TO} ${formatWib(
		model.trained_to * 1000,
		DATE_STYLE.DATE,
	)}`;
	return (
		<Panel
			title={ASSET_MESSAGE.MODEL_TITLE}
			actions={
				<button
					type="button"
					className={ui.button}
					disabled={props.retrain.isPending}
					onClick={(): void => props.retrain.mutate()}
				>
					{props.retrain.isPending ? ASSET_MESSAGE.RETRAINING : ASSET_MESSAGE.RETRAIN}
				</button>
			}
		>
			<dl className={styles.card}>
				<dt>{ASSET_MESSAGE.MODEL_VERSION}</dt>
				<dd>{model.version}</dd>
				<dt>{ASSET_MESSAGE.MODEL_TRAINED}</dt>
				<dd>
					{trained} ({formatNumber(model.training_windows, 0)} {ASSET_MESSAGE.MODEL_WINDOWS})
				</dd>
				<dt>{ASSET_MESSAGE.MODEL_REPLAY}</dt>
				<dd>
					{formatNumber(model.replayed_alerts_per_day, 3)} {ASSET_MESSAGE.MODEL_PER_DAY} (
					{ASSET_MESSAGE.MODEL_TARGET} {formatNumber(model.target_alerts_per_day, 2)})
				</dd>
				<dt>{ASSET_MESSAGE.MODEL_REST}</dt>
				<dd>{model.rest_check ? ASSET_MESSAGE.MODEL_REST_ON : ASSET_MESSAGE.MODEL_REST_OFF}</dd>
			</dl>
			<table className={styles.table}>
				<thead>
					<tr>
						<th>{ASSET_MESSAGE.MODEL_BANDS}</th>
						<th>{ASSET_MESSAGE.MODEL_BAND_LOAD}</th>
						<th>{ASSET_MESSAGE.MODEL_BAND_FLOW}</th>
						<th>{ASSET_MESSAGE.MODEL_TAIL}</th>
					</tr>
				</thead>
				<tbody>
					{A.map(model.bands, (band: TBand) => (
						<tr key={band.band}>
							<td>{REGIME_LABEL[band.name] ?? band.name}</td>
							<td>{formatPercent(band.current_share)}</td>
							<td>{formatPercent(band.flow_share)}</td>
							<td>{`${band.tail_method} ${formatNumber(band.tail_shape, 2)}`}</td>
						</tr>
					))}
				</tbody>
			</table>
			{props.retrain.data ? (
				<p className={styles.note}>
					{ASSET_MESSAGE.RETRAINED} {props.retrain.data.version}
				</p>
			) : null}
		</Panel>
	);
};
