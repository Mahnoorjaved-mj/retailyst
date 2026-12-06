import type { RouteObject } from "react-router";

import type { AppInfo } from "@shared/lib/apps";

export const stockApp: AppInfo = {
  key: "stock",
  name: "Stock",
  path: "/stock",
  description: "Forecast demand and know what to reorder before it runs out.",
  tagline: "Forecast and reorder",
};

// Core mounts these routes inside the logged-in layout. The layout and each page load on demand.
export const stockRoutes: RouteObject[] = [
  {
    path: "stock",
    lazy: async () => ({ Component: (await import("./components/StockLayout")).default }),
    children: [
      {
        index: true,
        lazy: async () => ({ Component: (await import("./pages/OverviewPage")).default }),
      },
      {
        path: "forecast",
        lazy: async () => ({ Component: (await import("./pages/ForecastPage")).default }),
      },
      {
        path: "reorder",
        lazy: async () => ({ Component: (await import("./pages/ReorderPage")).default }),
      },
      {
        path: "alerts",
        lazy: async () => ({ Component: (await import("./pages/AlertsPage")).default }),
      },
      {
        path: "dead-stock",
        lazy: async () => ({ Component: (await import("./pages/DeadStockPage")).default }),
      },
      {
        path: "velocity",
        lazy: async () => ({ Component: (await import("./pages/VelocityPage")).default }),
      },
      {
        path: "settings",
        lazy: async () => ({ Component: (await import("./pages/SettingsPage")).default }),
      },
    ],
  },
];
