import { readFileSync } from "node:fs";
import type { IncomingMessage, ServerResponse } from "node:http";
import { fileURLToPath } from "node:url";
import react from "@vitejs/plugin-react";
import type { Plugin, ProxyOptions } from "vite";
import { defineConfig } from "vitest/config";

const ROOT_PACKAGE = fileURLToPath(new URL("../package.json", import.meta.url));
const API_TARGET = process.env.API_URL ?? "http://127.0.0.1:8000";
const HEALTH_PATH = "/health";
const SERVICE = "asset-health-web";
const STATUS_OK = "ok";
const JSON_TYPE = "application/json";

type TPackage = { version: string };

const appVersion = (): string => (JSON.parse(readFileSync(ROOT_PACKAGE, "utf-8")) as TPackage).version;

const healthHandler =
	(version: string) =>
	(request: IncomingMessage, response: ServerResponse, next: () => void): void => {
		if (request.url !== HEALTH_PATH) {
			next();
			return;
		}
		response.setHeader("Content-Type", JSON_TYPE);
		response.end(JSON.stringify({ status: STATUS_OK, service: SERVICE, version }));
	};

const healthPlugin = (version: string): Plugin => ({
	name: "asset-health-web-health",
	configureServer: (server): void => {
		server.middlewares.use(healthHandler(version));
	},
	configurePreviewServer: (server): void => {
		server.middlewares.use(healthHandler(version));
	},
});

const proxy: Record<string, ProxyOptions> = {
	"/api": { target: API_TARGET },
};

export default defineConfig({
	plugins: [react(), healthPlugin(appVersion())],
	define: { __APP_VERSION__: JSON.stringify(appVersion()) },
	server: { host: "127.0.0.1", port: 5173, strictPort: true, proxy },
	preview: { host: "127.0.0.1", port: 4173, strictPort: true, proxy },
	test: {
		environment: "jsdom",
		setupFiles: ["src/test/setup.ts"],
		include: ["src/**/*.test.{ts,tsx}"],
	},
});
