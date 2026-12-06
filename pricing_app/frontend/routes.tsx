import type { RouteObject } from "react-router";

import type { AppInfo } from "@shared/lib/apps";

export const pricingApp: AppInfo = {
  key: "pricing",
  name: "Pricing",
  path: "/pricing",
  description: "See margins, track cost changes and get price suggestions within your rules.",
  tagline: "Margins and price suggestions",
};

// Core mounts these routes inside the logged-in layout. The layout and each page load on demand.
export const pricingRoutes: RouteObject[] = [
  {
    path: "pricing",
    lazy: async () => ({ Component: (await import("./components/PricingLayout")).default }),
    children: [
      {
        index: true,
        lazy: async () => ({ Component: (await import("./pages/OverviewPage")).default }),
      },
      {
        path: "margins",
        lazy: async () => ({ Component: (await import("./pages/MarginsPage")).default }),
      },
      {
        path: "cost-alerts",
        lazy: async () => ({ Component: (await import("./pages/CostAlertsPage")).default }),
      },
      {
        path: "suggestions",
        lazy: async () => ({ Component: (await import("./pages/SuggestionsPage")).default }),
      },
      {
        path: "sensitivity",
        lazy: async () => ({ Component: (await import("./pages/SensitivityPage")).default }),
      },
      {
        path: "rules",
        lazy: async () => ({ Component: (await import("./pages/RulesPage")).default }),
      },
    ],
  },
];
