import { readFileSync } from "node:fs";
import { join } from "node:path";
import { A, D } from "@mobily/ts-belt";
import { describe, expect, it } from "vitest";
import {
	AA_TEXT_CONTRAST,
	contrastRatio,
	MARK_PAIRS,
	NON_TEXT_CONTRAST,
	PALETTE,
	TEXT_PAIRS,
	type TPaletteKey,
} from "./tokens";

const TOKENS_CSS = join(process.cwd(), "src", "styles", "tokens.css");
const css = readFileSync(TOKENS_CSS, "utf-8").toLowerCase();

describe("Industrial clarity tokens", (): void => {
	it("defines every palette colour as a CSS variable", (): void => {
		A.forEach(D.values(PALETTE), (hex: string): void => {
			expect(css).toContain(hex);
		});
	});

	it("keeps the brief's core colours exactly", (): void => {
		expect([PALETTE.BG, PALETTE.SURFACE, PALETTE.LINE, PALETTE.INK, PALETTE.MUTED]).toEqual([
			"#f4f5f7",
			"#ffffff",
			"#d9dde3",
			"#1b2430",
			"#5b6675",
		]);
		expect([PALETTE.ALARM, PALETTE.WARNING, PALETTE.ADVISORY]).toEqual(["#d92d20", "#f79009", "#2e90fa"]);
	});

	it.each(TEXT_PAIRS)(
		"%s text on %s meets WCAG AA contrast",
		(foreground: TPaletteKey, background: TPaletteKey): void => {
			expect(contrastRatio(PALETTE[foreground], PALETTE[background])).toBeGreaterThanOrEqual(
				AA_TEXT_CONTRAST,
			);
		},
	);

	it.each(MARK_PAIRS)("%s marks stay visible on %s", (mark: TPaletteKey, background: TPaletteKey): void => {
		expect(contrastRatio(PALETTE[mark], PALETTE[background])).toBeGreaterThanOrEqual(NON_TEXT_CONTRAST);
	});

	it("never puts white text on warning amber, where it would fail AA", (): void => {
		expect(contrastRatio(PALETTE.ON_ALARM, PALETTE.WARNING)).toBeLessThan(AA_TEXT_CONTRAST);
	});
});
