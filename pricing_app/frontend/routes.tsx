import type { RouteObject } from "react-router";

import type { AppInfo } from "@shared/lib/apps";

export const pricingApp: AppInfo = {
  key: "pricing",
  name: "Pricing",
  path: "/pricing",
  description: "See margins, track cost changes and get price suggestions within your rules.",
  tagline: "Margins and price suggestions",
};

// Core mounts these routes inside the logged-in layout. Pages load on demand.
export const pricingRoutes: RouteObject[] = [
  {
    path: "pricing",
    lazy: async () => ({ Component: (await import("./pages/PricingHomePage")).default }),
  },
];
