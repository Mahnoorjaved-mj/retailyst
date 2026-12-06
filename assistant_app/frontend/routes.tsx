import type { RouteObject } from "react-router";

import type { AppInfo } from "@shared/lib/apps";

export const assistantApp: AppInfo = {
  key: "assistant",
  name: "AI Assistant",
  path: "/assistant",
  description: "Ask questions about your store in plain language.",
  tagline: "Ask anything about your store",
};

// Core mounts these routes inside the logged-in layout. Pages load on demand.
export const assistantRoutes: RouteObject[] = [
  {
    path: "assistant",
    lazy: async () => ({ Component: (await import("./pages/AssistantHomePage")).default }),
  },
];
