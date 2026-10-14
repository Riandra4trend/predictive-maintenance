import { A } from "@mobily/ts-belt";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { EApiError } from "../lib/api-client";
import { AssetTileCard } from "../pages/overview/_components/asset-tile";
import { arrangeAreas, keepTile } from "../pages/overview/_hooks/use-overview";
import { ASSET_STATE, SENSOR_STATUS, STATE_FILTER } from "../shared/domain";
import type { TAssetTile } from "../shared/types/plant";
import { ContributionBars } from "./charts/bars";
import { Sparkline } from "./charts/sparkline";
import { StateBadge } from "./state-badge";
import { EmptyState, ErrorState } from "./states";

const tile = (overrides: Partial<TAssetTile>): TAssetTile => ({
	asset_id: "P-101B",
	name: "Cooling water pump B",
	area: "Cooling water",
	asset_type: "pump",
	state: ASSET_STATE.ALARM,
	regime: "band_3",
	anomaly_index: 3.42,
	top_signal: "vibration_rms",
	trend: [0.2, 0.4, 1.3, 2.4],
	rul: { p10: 66, p50: 68, p90: 71, duty_fraction: 1, hi_now: 4.6, limit: 7.1 },
	model_version: 1,
	open_alert: null,
	sensor_issues: [],
	signals_usable: 5,
	...overrides,
});

describe("components", (): void => {
	it("labels every state in words next to its shape", (): void => {
		render(<StateBadge state={ASSET_STATE.ADVISORY} />);
		expect(screen.getByText("Sensor check")).toBeInTheDocument();
	});

	it("renders an asset tile with its range and leading signal", (): void => {
		render(
			<MemoryRouter>
				<AssetTileCard tile={tile({})} />
			</MemoryRouter>,
		);
		expect(screen.getByText("P-101B")).toBeInTheDocument();
		expect(screen.getByText("66 to 71 h running")).toBeInTheDocument();
		expect(screen.getByText(/Led by/)).toHaveTextContent("Led by Vibration");
		expect(screen.getByRole("link")).toHaveAttribute("href", "/assets/P-101B");
	});

	it("shows sensor issues on the tile", (): void => {
		render(
			<MemoryRouter>
				<AssetTileCard
					tile={tile({
						state: ASSET_STATE.ADVISORY,
						rul: null,
						sensor_issues: [{ signal: "bearing_temp", status: SENSOR_STATUS.STUCK }],
					})}
				/>
			</MemoryRouter>,
		);
		expect(screen.getByText("Bearing temperature · Stuck")).toBeInTheDocument();
	});

	it("ranks contribution bars and shows their share", (): void => {
		render(
			<ContributionBars
				label="shares"
				shares={[
					{ signal: "flow", share: 0.2 },
					{ signal: "vibration_rms", share: 0.8 },
				]}
			/>,
		);
		const items = screen.getAllByRole("listitem");
		expect(items[0]).toHaveTextContent("Vibration80%");
	});

	it("explains an error with its request reference and an empty state in words", (): void => {
		render(<ErrorState error={new EApiError("warehouse_not_ready", 503, "req-12345678")} />);
		expect(screen.getByRole("alert")).toHaveTextContent("No plant data yet");
		expect(screen.getByText("Reference req-12345678")).toBeInTheDocument();
		render(<EmptyState title="Nothing here" body="Choose another filter." />);
		expect(screen.getByText("Nothing here")).toBeInTheDocument();
	});

	it("filters and orders the overview by state", (): void => {
		const healthy = tile({ asset_id: "P-201A", state: ASSET_STATE.HEALTHY, rul: null });
		const alarm = tile({});
		const stopped = tile({ asset_id: "P-201B", state: ASSET_STATE.STOPPED, rul: null });
		expect(keepTile(healthy, STATE_FILTER.ATTENTION)).toBe(false);
		expect(keepTile(stopped, STATE_FILTER.STOPPED)).toBe(true);
		const areas = arrangeAreas([{ name: "A", assets: [healthy, stopped, alarm] }], STATE_FILTER.ALL);
		expect(A.map(areas[0]?.assets ?? [], (item: TAssetTile): string => item.asset_id)).toEqual([
			"P-101B",
			"P-201A",
			"P-201B",
		]);
	});

	it("draws the sparkline in pixels, healthy values low and over-limit values high", (): void => {
		const { container } = render(
			<Sparkline values={[0, 0.5, 2.5, null, 0.1]} label="trend" accent="#d92d20" />,
		);
		const line = container.querySelector("path")?.getAttribute("d") ?? "";
		const ys = A.map([...line.matchAll(/[ML](-?[\d.]+) (-?[\d.]+)/g)], (match: RegExpExecArray): number =>
			Number(match[2]),
		);
		expect(ys).toHaveLength(4);
		expect(A.every(ys, (value: number): boolean => value >= 0 && value <= 34)).toBe(true);
		expect(ys[0]).toBeGreaterThan(ys[2] ?? Number.POSITIVE_INFINITY);
	});
});
