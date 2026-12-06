import type { RouteObject } from "react-router";

import type { AppInfo } from "@shared/lib/apps";

export const assortmentApp: AppInfo = {
  key: "assortment",
  name: "Assortment",
  path: "/assortment",
  description: "Find products bought together, build bundles and plan shelves.",
  tagline: "Products bought together",
};

// Core mounts these routes inside the logged-in layout. The layout and each page load on demand.
export const assortmentRoutes: RouteObject[] = [
  {
    path: "assortment",
    lazy: async () => ({ Component: (await import("./components/AssortmentLayout")).default }),
    children: [
      {
        index: true,
        lazy: async () => ({ Component: (await import("./pages/OverviewPage")).default }),
      },
      {
        path: "bought-together",
        lazy: async () => ({ Component: (await import("./pages/BoughtTogetherPage")).default }),
      },
      {
        path: "recommendations",
        lazy: async () => ({ Component: (await import("./pages/RecommendationsPage")).default }),
      },
      {
        path: "bundles",
        lazy: async () => ({ Component: (await import("./pages/BundlesPage")).default }),
      },
      {
        path: "shelf",
        lazy: async () => ({ Component: (await import("./pages/ShelfPage")).default }),
      },
      {
        path: "branches",
        lazy: async () => ({ Component: (await import("./pages/BranchComparisonPage")).default }),
      },
      {
        path: "seasonal",
        lazy: async () => ({ Component: (await import("./pages/SeasonalPage")).default }),
      },
    ],
  },
];
