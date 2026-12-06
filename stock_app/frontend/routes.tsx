import type { RouteObject } from "react-router";

import type { AppInfo } from "@shared/lib/apps";

export const stockApp: AppInfo = {
  key: "stock",
  name: "Stock",
  path: "/stock",
  description: "Forecast demand and know what to reorder before it runs out.",
  tagline: "Forecast and reorder",
};

// Core mounts these routes inside the logged-in layout. Pages load on demand.
export const stockRoutes: RouteObject[] = [
  {
    path: "stock",
    lazy: async () => ({ Component: (await import("./pages/StockHomePage")).default }),
  },
];
