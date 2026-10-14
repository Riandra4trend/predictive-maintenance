import { match } from "ts-pattern";
import { REGIME_LABEL } from "../../messages/domain/message";
import { REGIME } from "../../shared/domain";
import { PALETTE } from "../../theme/tokens";

export const regimeFill = (regime: string): string =>
	match(regime)
		.with(REGIME.BAND_1, (): string => PALETTE.REGIME_1)
		.with(REGIME.BAND_2, (): string => PALETTE.REGIME_2)
		.with(REGIME.BAND_3, (): string => PALETTE.REGIME_3)
		.with(REGIME.STOPPED, (): string => PALETTE.SURFACE)
		.otherwise((): string => PALETTE.REGIME_TRANSIENT);

export const REGIME_LEGEND = [
	{ key: REGIME.BAND_1, label: REGIME_LABEL[REGIME.BAND_1] ?? "", swatch: PALETTE.REGIME_1 },
	{ key: REGIME.BAND_2, label: REGIME_LABEL[REGIME.BAND_2] ?? "", swatch: PALETTE.REGIME_2 },
	{ key: REGIME.BAND_3, label: REGIME_LABEL[REGIME.BAND_3] ?? "", swatch: PALETTE.REGIME_3 },
	{ key: REGIME.TRANSIENT, label: REGIME_LABEL[REGIME.TRANSIENT] ?? "", swatch: PALETTE.REGIME_TRANSIENT },
	{ key: REGIME.STOPPED, label: REGIME_LABEL[REGIME.STOPPED] ?? "", swatch: PALETTE.STOPPED },
];
