import type { RouteObject } from "react-router";

import { assistantApp, assistantRoutes } from "@assistant/routes";
import { assortmentApp, assortmentRoutes } from "@assortment/routes";
import { pricingApp, pricingRoutes } from "@pricing/routes";
import type { AppInfo } from "@shared/lib/apps";
import { stockApp, stockRoutes } from "@stock/routes";

/** The four child apps, in sidebar order. Each app owns its screens in apps/<app>/frontend. */
export const APPS: AppInfo[] = [assortmentApp, stockApp, pricingApp, assistantApp];

export const APP_ROUTES: RouteObject[] = [
  ...assortmentRoutes,
  ...stockRoutes,
  ...pricingRoutes,
  ...assistantRoutes,
];
