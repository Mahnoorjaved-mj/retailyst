import type { RouteObject } from "react-router";

import type { AppInfo } from "@shared/lib/apps";

export const assortmentApp: AppInfo = {
  key: "assortment",
  name: "Assortment",
  path: "/assortment",
  description: "Find products bought together, build bundles and plan shelves.",
};

// Core mounts these routes inside the logged-in layout. Pages load on demand.
export const assortmentRoutes: RouteObject[] = [
  {
    path: "assortment",
    lazy: async () => ({ Component: (await import("./pages/AssortmentHomePage")).default }),
  },
];
