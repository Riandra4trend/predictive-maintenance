import { A } from "@mobily/ts-belt";
import type { FC, PointerEvent, ReactElement, ReactNode } from "react";
import { DATE_STYLE, formatNumber, formatWib } from "../../lib/format";
import type { TScale } from "../../lib/scales";
import { PALETTE } from "../../theme/tokens";
import styles from "./charts.module.css";

export type TFrame = {
	left: number;
	right: number;
	top: number;
	bottom: number;
	width: number;
	height: number;
};

export const plotFrame = (
	width: number,
	height: number,
	left = 44,
	bottom = 22,
	top = 8,
	right = 12,
): TFrame => ({
	left,
	right: width - right,
	top,
	bottom: height - bottom,
	width,
	height,
});

type TTimeAxisProps = { frame: TFrame; x: TScale; ticks: readonly number[]; daily: boolean };

export const TimeAxis: FC<TTimeAxisProps> = (props): ReactElement => (
	<g className={styles.axis}>
		<line x1={props.frame.left} x2={props.frame.right} y1={props.frame.bottom} y2={props.frame.bottom} />
		{A.map(props.ticks, (tick: number) => (
			<text key={tick} x={props.x(tick)} y={props.frame.bottom + 15} textAnchor="middle">
				{formatWib(tick, props.daily ? DATE_STYLE.DATE : DATE_STYLE.TIME)}
			</text>
		))}
	</g>
);

type TValueAxisProps = { frame: TFrame; y: TScale; ticks: readonly number[]; digits?: number; unit?: string };

export const ValueAxis: FC<TValueAxisProps> = (props): ReactElement => (
	<g className={styles.axis}>
		{A.map(props.ticks, (tick: number) => (
			<g key={tick}>
				<line
					className={styles.grid}
					x1={props.frame.left}
					x2={props.frame.right}
					y1={props.y(tick)}
					y2={props.y(tick)}
				/>
				<text x={props.frame.left - 6} y={props.y(tick) + 4} textAnchor="end">
					{formatNumber(tick, props.digits ?? 1)}
				</text>
			</g>
		))}
		{props.unit ? (
			<text x={props.frame.left - 6} y={props.frame.top - 1} textAnchor="end" className={styles.unit}>
				{props.unit}
			</text>
		) : null}
	</g>
);

export type TBand = { from: number; to: number };

type TShadingProps = { frame: TFrame; x: TScale; bands: readonly TBand[]; fill?: string };

export const Shading: FC<TShadingProps> = (props): ReactElement => (
	<g>
		{A.map(props.bands, (band: TBand) => (
			<rect
				key={band.from}
				x={props.x(band.from)}
				y={props.frame.top}
				width={Math.max(1, props.x(band.to) - props.x(band.from))}
				height={props.frame.bottom - props.frame.top}
				fill={props.fill ?? PALETTE.STOPPED}
			/>
		))}
	</g>
);

type THoverLayerProps = {
	frame: TFrame;
	positions: readonly number[];
	onHover: (index: number | null) => void;
	label: string;
};

export const HoverLayer: FC<THoverLayerProps> = (props): ReactElement => {
	const locate = (event: PointerEvent<SVGRectElement>): void => {
		const box = event.currentTarget.getBoundingClientRect();
		const pointer =
			props.frame.left + ((event.clientX - box.left) / box.width) * (props.frame.right - props.frame.left);
		const nearest = A.reduceWithIndex(
			props.positions,
			0,
			(best: number, position: number, index: number): number =>
				Math.abs(position - pointer) < Math.abs((props.positions[best] ?? 0) - pointer) ? index : best,
		);
		props.onHover(props.positions.length ? nearest : null);
	};
	return (
		<rect
			x={props.frame.left}
			y={props.frame.top}
			width={Math.max(0, props.frame.right - props.frame.left)}
			height={Math.max(0, props.frame.bottom - props.frame.top)}
			fill="transparent"
			aria-label={props.label}
			onPointerMove={locate}
			onPointerLeave={(): void => props.onHover(null)}
		/>
	);
};

type TCrosshairProps = { frame: TFrame; x: number | null };

export const Crosshair: FC<TCrosshairProps> = (props): ReactElement => (
	<g>
		{props.x === null ? null : (
			<line
				className={styles.crosshair}
				x1={props.x}
				x2={props.x}
				y1={props.frame.top}
				y2={props.frame.bottom}
			/>
		)}
	</g>
);

type TTooltipProps = { left: number; width: number; children: ReactNode };

export const Tooltip: FC<TTooltipProps> = (props): ReactElement => {
	const flip = props.left > props.width * 0.62;
	return (
		<div
			className={styles.tooltip}
			style={flip ? { right: props.width - props.left + 12 } : { left: props.left + 12 }}
			role="status"
		>
			{props.children}
		</div>
	);
};
