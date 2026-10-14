import { createBrowserRouter } from "react-router-dom";
import { AlertsPage } from "../pages/alerts/alerts-page";
import { AssetPage } from "../pages/asset/asset-page";
import { NotFoundPage } from "../pages/not-found/not-found-page";
import { OverviewPage } from "../pages/overview/overview-page";
import { ReportPage } from "../pages/report/report-page";
import { RulPage } from "../pages/rul/rul-page";
import { SensorsPage } from "../pages/sensors/sensors-page";
import { ROUTE } from "../shared/paths";
import { AppShell } from "./_components/app-shell";

export const router = createBrowserRouter([
	{
		path: ROUTE.OVERVIEW,
		element: <AppShell />,
		children: [
			{ index: true, element: <OverviewPage /> },
			{ path: ROUTE.ASSET, element: <AssetPage /> },
			{ path: ROUTE.ALERTS, element: <AlertsPage /> },
			{ path: ROUTE.SENSORS, element: <SensorsPage /> },
			{ path: ROUTE.RUL, element: <RulPage /> },
			{ path: ROUTE.REPORT, element: <ReportPage /> },
			{ path: ROUTE.ANY, element: <NotFoundPage /> },
		],
	},
]);
