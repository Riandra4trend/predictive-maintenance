import type { FC, ReactElement } from "react";
import { match } from "ts-pattern";
import { SHAPE, type TShape } from "../lib/tone";
import { PALETTE } from "../theme/tokens";

type TStateIconProps = { shape: TShape; size?: number };

const MARK = { BANG: "!", INFO: "i" } as const;

export const StateIcon: FC<TStateIconProps> = (props): ReactElement => {
	const size = props.size ?? 14;
	return (
		<svg width={size} height={size} viewBox="0 0 16 16" aria-hidden="true" focusable="false">
			{match(props.shape)
				.with(
					SHAPE.TRIANGLE,
					(): ReactElement => (
						<g>
							<path d="M8 1.2 15.2 14H0.8Z" fill={PALETTE.ALARM} stroke={PALETTE.ON_ALARM} strokeWidth="1" />
							<text x="8" y="12.4" textAnchor="middle" fontSize="9" fontWeight="700" fill={PALETTE.ON_ALARM}>
								{MARK.BANG}
							</text>
						</g>
					),
				)
				.with(
					SHAPE.DIAMOND,
					(): ReactElement => (
						<path d="M8 1 15 8 8 15 1 8Z" fill={PALETTE.WARNING} stroke={PALETTE.INK} strokeWidth="1" />
					),
				)
				.with(
					SHAPE.CIRCLE,
					(): ReactElement => (
						<g>
							<circle cx="8" cy="8" r="6.6" fill={PALETTE.ADVISORY} stroke={PALETTE.INK} strokeWidth="1" />
							<text x="8" y="11.6" textAnchor="middle" fontSize="9.5" fontWeight="700" fill={PALETTE.INK}>
								{MARK.INFO}
							</text>
						</g>
					),
				)
				.with(
					SHAPE.RING,
					(): ReactElement => (
						<circle cx="8" cy="8" r="5.2" fill="none" stroke={PALETTE.MUTED} strokeWidth="1.6" />
					),
				)
				.with(
					SHAPE.SQUARE,
					(): ReactElement => (
						<rect
							x="3"
							y="3"
							width="10"
							height="10"
							rx="1.5"
							fill="none"
							stroke={PALETTE.MUTED}
							strokeWidth="1.6"
						/>
					),
				)
				.with(
					SHAPE.DASHED,
					(): ReactElement => (
						<circle
							cx="8"
							cy="8"
							r="5.2"
							fill="none"
							stroke={PALETTE.MUTED}
							strokeWidth="1.6"
							strokeDasharray="2.4 2"
						/>
					),
				)
				.exhaustive()}
		</svg>
	);
};
