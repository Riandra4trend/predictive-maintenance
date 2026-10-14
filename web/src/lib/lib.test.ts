import { afterEach, describe, expect, it, vi } from "vitest";
import {
	ALERT_KIND,
	ASSET_STATE,
	CONDITION,
	ROUTE_TEAM,
	SENSOR_STATUS,
	SEVERITY,
	WORKFLOW,
} from "../shared/domain";
import type { TAlert } from "../shared/types/alerts";
import { alertTitle, rankedSignals } from "./alert-text";
import { EApiError, errorReference, errorText, getJson } from "./api-client";
import { DATE_STYLE, formatHours, formatIndex, formatRange, formatWib } from "./format";
import { redact } from "./logger";
import { indices, linearScale, niceTicks, timeTicks } from "./scales";
import { issueSegments, segments } from "./series";
import { linePath } from "./svg-path";
import { SHAPE, stateShape, stateTone, TONE } from "./tone";
import { mapView, VIEW } from "./view";

const NOON_WIB = Date.UTC(2026, 9, 12, 5, 0);

const alert = (overrides: Partial<TAlert>): TAlert => ({
	alert_id: "MA-261012-1200-P101B",
	asset_id: "P-101B",
	kind: ALERT_KIND.MACHINE,
	route: ROUTE_TEAM.RELIABILITY,
	severity: SEVERITY.ALARM,
	condition: CONDITION.ACTIVE,
	workflow: WORKFLOW.NEW,
	signal: null,
	sensor_status: null,
	opened_at: NOON_WIB,
	last_active_at: NOON_WIB,
	cleared_at: null,
	acknowledged_at: null,
	acknowledged_by: null,
	resolved_at: null,
	resolved_by: null,
	verdict: null,
	finding: null,
	note: null,
	peak_index: 3.2,
	window_count: 12,
	regime_at_open: 1,
	contributions: { vibration_rms: 0.6, bearing_temp: 0.3, flow: 0.1 },
	model_version: 1,
	rul_p10_hours: null,
	...overrides,
});

describe("formatting", (): void => {
	it("shows plant time in WIB, 24-hour", (): void => {
		expect(formatWib(NOON_WIB, DATE_STYLE.TIME)).toBe("12:00");
		expect(formatWib(NOON_WIB, DATE_STYLE.DATETIME)).toBe("12 Oct 12:00");
	});

	it("keeps hours short and switches to days for long spans", (): void => {
		expect(formatHours(68.4)).toBe("68 h");
		expect(formatHours(96)).toBe("4.0 d");
		expect(formatRange(66.2, 71.8)).toBe("66 to 72");
		expect(formatIndex(1.234)).toBe("1.23");
		expect(formatIndex(52.4)).toBe("52");
		expect(formatIndex(null)).toBe("-");
	});
});

describe("scales and series", (): void => {
	it("maps domains to ranges and picks round ticks", (): void => {
		expect(linearScale([0, 10], [0, 100])(2.5)).toBe(25);
		expect(niceTicks([0, 8], 4)).toEqual([0, 2, 4, 6, 8]);
		expect(indices(0)).toEqual([]);
		expect(indices(3)).toEqual([0, 1, 2]);
	});

	it("places time ticks on WIB hours", (): void => {
		const ticks = timeTicks([NOON_WIB - 6 * 3_600_000, NOON_WIB], 6);
		expect(ticks).toContain(NOON_WIB);
		expect(formatWib(ticks[0] ?? 0, DATE_STYLE.TIME)).toBe("06:00");
	});

	it("merges consecutive windows into segments and keeps only sensor issues", (): void => {
		const starts = [0, 10, 20, 30];
		expect(segments(starts, ["a", "a", "b", "a"], 10)).toEqual([
			{ from: 0, to: 20, value: "a" },
			{ from: 20, to: 30, value: "b" },
			{ from: 30, to: 40, value: "a" },
		]);
		const statuses = [SENSOR_STATUS.OK, SENSOR_STATUS.STUCK, SENSOR_STATUS.STUCK, SENSOR_STATUS.GAP];
		expect(issueSegments(starts, statuses, 10)).toEqual([{ from: 10, to: 30, value: SENSOR_STATUS.STUCK }]);
	});

	it("breaks a line where windows were not scored", (): void => {
		expect(linePath([0, 1, 2, 3], [1, null, 2, 3])).toBe("M0.0 1.0M2.0 2.0L3.0 3.0");
	});
});

describe("alerts and states", (): void => {
	it("names a machine alert by its leading signals and a sensor alert by its symptom", (): void => {
		expect(rankedSignals({ flow: 0.1, vibration_rms: 0.6 })).toEqual(["vibration_rms", "flow"]);
		expect(alertTitle(alert({}))).toBe("Abnormal behaviour led by vibration, bearing temperature");
		const sensor = alert({
			kind: ALERT_KIND.SENSOR,
			signal: "bearing_temp",
			sensor_status: SENSOR_STATUS.STUCK,
		});
		expect(alertTitle(sensor)).toBe("Bearing temperature reading frozen");
	});

	it("gives every state its own shape so colour never stands alone", (): void => {
		expect(stateShape(ASSET_STATE.ALARM)).toBe(SHAPE.TRIANGLE);
		expect(stateShape(ASSET_STATE.WARNING)).toBe(SHAPE.DIAMOND);
		expect(stateShape(ASSET_STATE.ADVISORY)).toBe(SHAPE.CIRCLE);
		expect(stateTone(ASSET_STATE.HEALTHY)).toBe(TONE.NEUTRAL);
	});
});

describe("logging and the API client", (): void => {
	afterEach((): void => {
		vi.restoreAllMocks();
	});

	it("redacts technician names, notes and contact details", (): void => {
		expect(redact({ resolved_by: "Rudi H.", note: "x", path: "/api" })).toEqual({
			resolved_by: "***",
			note: "***",
			path: "/api",
		});
		expect(redact("call 081234567890")).toBe("call ***");
	});

	it("turns an error envelope into a typed error with its reference", async (): Promise<void> => {
		const body = {
			error: { code: "unknown_asset", message: "x", details: null, request_id: "req-12345678" },
		};
		vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(JSON.stringify(body), { status: 404 }));
		const failure = await getJson("/api/assets/X-1").catch((error: unknown): unknown => error);
		expect(failure).toBeInstanceOf(EApiError);
		expect(errorText(failure)).toBe("This asset is not in the register.");
		expect(errorReference(failure)).toBe("req-12345678");
	});

	it("maps a ready view and leaves loading and errors alone", (): void => {
		expect(mapView({ kind: VIEW.READY, data: 2 }, (value: number): number => value * 2)).toEqual({
			kind: VIEW.READY,
			data: 4,
		});
		expect(mapView({ kind: VIEW.LOADING }, (value: number): number => value)).toEqual({ kind: VIEW.LOADING });
	});
});
