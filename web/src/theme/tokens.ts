import { A } from "@mobily/ts-belt";

export const PALETTE = {
	BG: "#f4f5f7",
	SURFACE: "#ffffff",
	SURFACE_SUNKEN: "#eef0f3",
	LINE: "#d9dde3",
	LINE_STRONG: "#b9c0ca",
	INK: "#1b2430",
	MUTED: "#5b6675",
	ALARM: "#d92d20",
	WARNING: "#f79009",
	ADVISORY: "#2e90fa",
	ALARM_SOFT: "#fef3f2",
	WARNING_SOFT: "#fffaeb",
	ADVISORY_SOFT: "#eff8ff",
	ALARM_INK: "#b42318",
	WARNING_INK: "#93370d",
	ADVISORY_INK: "#175cd3",
	NORMAL_BAND: "#e6e9ee",
	STOPPED: "#f1f3f5",
	REGIME_TRANSIENT: "#e3e6eb",
	REGIME_1: "#c9cfd8",
	REGIME_2: "#a9b1bd",
	REGIME_3: "#8a94a3",
	SELECTED: "#e8ebef",
	ON_ALARM: "#ffffff",
} as const;
export type TPaletteKey = keyof typeof PALETTE;

export const TEXT_PAIRS: [TPaletteKey, TPaletteKey][] = [
	["INK", "BG"],
	["INK", "SURFACE"],
	["MUTED", "BG"],
	["MUTED", "SURFACE"],
	["MUTED", "SURFACE_SUNKEN"],
	["INK", "SELECTED"],
	["ON_ALARM", "ALARM"],
	["INK", "WARNING"],
	["INK", "ADVISORY"],
	["ALARM", "SURFACE"],
	["ALARM_INK", "ALARM_SOFT"],
	["WARNING_INK", "WARNING_SOFT"],
	["ADVISORY_INK", "ADVISORY_SOFT"],
	["WARNING_INK", "SURFACE"],
	["ADVISORY_INK", "SURFACE"],
];

export const MARK_PAIRS: [TPaletteKey, TPaletteKey][] = [
	["LINE_STRONG", "SURFACE"],
	["REGIME_3", "SURFACE"],
	["WARNING", "SURFACE"],
	["ADVISORY", "SURFACE"],
];

export const AA_TEXT_CONTRAST = 4.5;
export const NON_TEXT_CONTRAST = 1.6;

const HEX_RED = [1, 3] as const;
const HEX_GREEN = [3, 5] as const;
const HEX_BLUE = [5, 7] as const;
const HEX_RADIX = 16;

const channel = (value: number): number => {
	const unit = value / 255;
	return unit <= 0.03928 ? unit / 12.92 : ((unit + 0.055) / 1.055) ** 2.4;
};

export const luminance = (hex: string): number => {
	const red = Number.parseInt(hex.slice(...HEX_RED), HEX_RADIX);
	const green = Number.parseInt(hex.slice(...HEX_GREEN), HEX_RADIX);
	const blue = Number.parseInt(hex.slice(...HEX_BLUE), HEX_RADIX);
	return 0.2126 * channel(red) + 0.7152 * channel(green) + 0.0722 * channel(blue);
};

export const contrastRatio = (foreground: string, background: string): number => {
	const [light, dark] = A.sort(
		[luminance(foreground), luminance(background)],
		(first: number, second: number): number => second - first,
	);
	return ((light ?? 0) + 0.05) / ((dark ?? 0) + 0.05);
};
