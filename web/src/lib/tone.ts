import { match } from "ts-pattern";
import { ASSET_STATE, SEVERITY, type TAssetState, type TSeverity } from "../shared/domain";

export const TONE = {
	ALARM: "alarm",
	WARNING: "warning",
	ADVISORY: "advisory",
	NEUTRAL: "neutral",
	QUIET: "quiet",
} as const;
export type TTone = (typeof TONE)[keyof typeof TONE];

export const SHAPE = {
	TRIANGLE: "triangle",
	DIAMOND: "diamond",
	CIRCLE: "circle",
	RING: "ring",
	SQUARE: "square",
	DASHED: "dashed",
} as const;
export type TShape = (typeof SHAPE)[keyof typeof SHAPE];

export const stateTone = (state: TAssetState): TTone =>
	match(state)
		.with(ASSET_STATE.ALARM, (): TTone => TONE.ALARM)
		.with(ASSET_STATE.WARNING, (): TTone => TONE.WARNING)
		.with(ASSET_STATE.ADVISORY, (): TTone => TONE.ADVISORY)
		.with(ASSET_STATE.HEALTHY, (): TTone => TONE.NEUTRAL)
		.with(ASSET_STATE.STOPPED, ASSET_STATE.NO_DATA, (): TTone => TONE.QUIET)
		.exhaustive();

export const stateShape = (state: TAssetState): TShape =>
	match(state)
		.with(ASSET_STATE.ALARM, (): TShape => SHAPE.TRIANGLE)
		.with(ASSET_STATE.WARNING, (): TShape => SHAPE.DIAMOND)
		.with(ASSET_STATE.ADVISORY, (): TShape => SHAPE.CIRCLE)
		.with(ASSET_STATE.HEALTHY, (): TShape => SHAPE.RING)
		.with(ASSET_STATE.STOPPED, (): TShape => SHAPE.SQUARE)
		.with(ASSET_STATE.NO_DATA, (): TShape => SHAPE.DASHED)
		.exhaustive();

export const severityState = (severity: TSeverity): TAssetState =>
	match(severity)
		.with(SEVERITY.ALARM, (): TAssetState => ASSET_STATE.ALARM)
		.with(SEVERITY.WARNING, (): TAssetState => ASSET_STATE.WARNING)
		.with(SEVERITY.ADVISORY, (): TAssetState => ASSET_STATE.ADVISORY)
		.exhaustive();

export const needsAttention = (state: TAssetState): boolean =>
	state === ASSET_STATE.ALARM || state === ASSET_STATE.WARNING;
