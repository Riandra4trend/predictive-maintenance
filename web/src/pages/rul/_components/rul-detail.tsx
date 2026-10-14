import { A } from "@mobily/ts-belt";
import type { FC, ReactElement } from "react";
import { Link } from "react-router-dom";
import { RulChart } from "../../../components/charts/rul-chart";
import { Legend } from "../../../components/segmented";
import {
	DATE_STYLE,
	formatNumber,
	formatPercent,
	formatRange,
	formatWib,
	unitLabel,
} from "../../../lib/format";
import { RUL_STATUS_LABEL } from "../../../messages/domain/message";
import { FORMAT_MESSAGE } from "../../../messages/format/message";
import { RUL_MESSAGE } from "../../../messages/rul/message";
import { RUL_STATUS } from "../../../shared/domain";
import { assetRoute } from "../../../shared/paths";
import type { TRulDetail } from "../../../shared/types/insight";
import { PALETTE } from "../../../theme/tokens";
import styles from "./rul.module.css";

type TRulDetailProps = { detail: TRulDetail };

type TTrendRow = { as_of: number; p10: number | null; p50: number | null; p90: number | null };

const TREND_ROWS = 8;
const LEGEND_KEY = { HI: "hi", FIT: "fit", BAND: "band", LIMIT: "limit", CROSSING: "crossing" } as const;

const LEGEND = [
	{ key: LEGEND_KEY.HI, label: RUL_MESSAGE.HI, swatch: PALETTE.INK },
	{ key: LEGEND_KEY.FIT, label: RUL_MESSAGE.FIT, swatch: PALETTE.INK, line: true },
	{ key: LEGEND_KEY.BAND, label: RUL_MESSAGE.BAND, swatch: PALETTE.NORMAL_BAND },
	{ key: LEGEND_KEY.LIMIT, label: RUL_MESSAGE.LIMIT, swatch: PALETTE.INK, line: true },
	{ key: LEGEND_KEY.CROSSING, label: RUL_MESSAGE.HISTOGRAM, swatch: PALETTE.WARNING },
];

export const RulDetail: FC<TRulDetailProps> = (props): ReactElement => {
	const detail = props.detail;
	const ready = detail.status === RUL_STATUS.OK;
	const unit = unitLabel(detail.unit);
	const duty = detail.duty_fraction ?? 0;
	const calendarDays = ready && duty > 0 ? (detail.p50 ?? 0) / duty / 24 : null;
	const history = detail.trend ?? [];
	const trend = A.sliceToEnd(history, Math.max(0, history.length - TREND_ROWS)) as readonly TTrendRow[];
	return (
		<div className={styles.detail}>
			<div className={styles.head}>
				<Link to={assetRoute(detail.asset_id)} className={styles.asset}>
					{`${detail.asset_id}${FORMAT_MESSAGE.SEPARATOR}${detail.name}`}
				</Link>
				{ready ? (
					<p className={styles.headline}>
						<span className={styles.range}>{formatRange(detail.p10, detail.p90)}</span>
						<span>{RUL_MESSAGE.RUNNING_HOURS}</span>
					</p>
				) : (
					<p className={styles.muted}>{RUL_STATUS_LABEL[detail.status]}</p>
				)}
				<p className={styles.muted}>
					{ready
						? `${RUL_MESSAGE.MEDIAN} ${formatNumber(detail.p50, 0)} ${RUL_MESSAGE.HOURS}`
						: RUL_MESSAGE.NOT_ENOUGH}
					{calendarDays !== null
						? `${FORMAT_MESSAGE.SEPARATOR}${RUL_MESSAGE.CALENDAR} ${formatNumber(calendarDays, 1)} ${RUL_MESSAGE.DAYS}`
						: null}
					{`${FORMAT_MESSAGE.SEPARATOR}${RUL_MESSAGE.DUTY} ${formatPercent(duty)}${FORMAT_MESSAGE.SEPARATOR}${RUL_MESSAGE.R2} ${formatNumber(detail.r2, 2)}`}
				</p>
			</div>
			{(detail.history ?? []).length > 0 ? <RulChart detail={detail} unitLabel={unit} /> : null}
			<p className={styles.axisNote}>{RUL_MESSAGE.X_AXIS}</p>
			<Legend items={LEGEND} />
			{trend.length > 0 ? (
				<section className={styles.trend}>
					<h3 className={styles.trendTitle}>{RUL_MESSAGE.TREND_TITLE}</h3>
					<table className={styles.table}>
						<tbody>
							{A.map(A.reverse(trend), (row: TTrendRow) => (
								<tr key={row.as_of}>
									<td>{formatWib(row.as_of, DATE_STYLE.DATETIME)}</td>
									<td>{`${formatRange(row.p10, row.p90)} ${RUL_MESSAGE.HOURS}`}</td>
									<td>{`${RUL_MESSAGE.MEDIAN} ${formatNumber(row.p50, 0)} ${RUL_MESSAGE.HOURS}`}</td>
								</tr>
							))}
						</tbody>
					</table>
				</section>
			) : null}
		</div>
	);
};
