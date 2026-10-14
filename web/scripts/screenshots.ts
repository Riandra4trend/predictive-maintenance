import { mkdirSync } from "node:fs";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
import type { A as TBeltArray } from "@mobily/ts-belt";
import { type Browser, chromium, type Page } from "playwright-core";

type TShot = { file: string; path: () => Promise<string>; ready: (page: Page) => Promise<void> };
type TAlertRow = { alert_id: string; asset_id: string; kind: string };
type TAlertList = { items: TAlertRow[] };
type TBelt = { A: typeof TBeltArray };

const { A } = createRequire(import.meta.url)("@mobily/ts-belt") as TBelt;

const BASE_URL = process.env.SCREENSHOT_URL ?? "http://127.0.0.1:8000";
const OUT_DIR = fileURLToPath(new URL("../../docs/screenshots/", import.meta.url));
const VIEWPORT = { width: 1440, height: 900 };
const CHANNEL = "chrome";
const SETTLE_MS = 1500;
const FOCUS_ASSET = "F-401A";
const ALERTS_API = "/api/alerts?status=active&kind=machine";

const settle = async (page: Page): Promise<void> => {
	await page.waitForTimeout(SETTLE_MS);
};

const focusAlert = async (): Promise<string> => {
	const response = await fetch(`${BASE_URL}${ALERTS_API}`);
	const list = (await response.json()) as TAlertList;
	const chosen =
		A.find(list.items, (row: TAlertRow): boolean => row.asset_id === FOCUS_ASSET) ?? A.head(list.items);
	return `/alerts?alert=${chosen?.alert_id ?? ""}`;
};

const overview = async (page: Page): Promise<void> => {
	await page
		.getByRole("link", { name: new RegExp(FOCUS_ASSET) })
		.first()
		.waitFor();
	await settle(page);
};

const asset = async (page: Page): Promise<void> => {
	await page.getByRole("img", { name: "Anomaly index" }).waitFor();
	await page.getByRole("img", { name: "Flow" }).waitFor();
	await settle(page);
	const chart = page.getByRole("img", { name: "Anomaly index" });
	const box = await chart.boundingBox();
	if (box) {
		await page.mouse.move(box.x + box.width * 0.86, box.y + box.height * 0.45);
	}
	await settle(page);
};

const alerts = async (page: Page): Promise<void> => {
	await page.getByText("Signals behind it").waitFor();
	await page.getByText("Precision of machine alerts by week").waitFor();
	await settle(page);
};

const remainingLife = async (page: Page): Promise<void> => {
	await page.getByRole("img", { name: "Health indicator and projection" }).waitFor();
	await settle(page);
};

const sensors = async (page: Page): Promise<void> => {
	await page.getByText("Latest window, every instrument").waitFor();
	await settle(page);
};

const SHOTS: TShot[] = [
	{ file: "01-plant-overview.png", path: async (): Promise<string> => "/", ready: overview },
	{ file: "02-asset-detail.png", path: async (): Promise<string> => `/assets/${FOCUS_ASSET}`, ready: asset },
	{ file: "03-alert-inbox.png", path: focusAlert, ready: alerts },
	{
		file: "04-remaining-life.png",
		path: async (): Promise<string> => `/remaining-life?asset=${FOCUS_ASSET}`,
		ready: remainingLife,
	},
	{ file: "05-sensor-health.png", path: async (): Promise<string> => "/sensors", ready: sensors },
];

const capture = async (browser: Browser, shot: TShot): Promise<void> => {
	const page = await browser.newPage({ viewport: VIEWPORT, deviceScaleFactor: 1 });
	try {
		await page.goto(`${BASE_URL}${await shot.path()}`, { waitUntil: "load" });
		await shot.ready(page);
		await page.screenshot({ path: `${OUT_DIR}${shot.file}` });
		process.stdout.write(`${JSON.stringify({ event: "screenshot_saved", file: shot.file })}\n`);
	} finally {
		await page.close();
	}
};

const main = async (): Promise<void> => {
	mkdirSync(OUT_DIR, { recursive: true });
	const browser = await chromium.launch({ channel: CHANNEL, headless: true });
	try {
		for (const shot of SHOTS) {
			await capture(browser, shot);
		}
	} finally {
		await browser.close();
	}
};

await main();
