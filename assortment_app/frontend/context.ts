import { createContext, useContext, useEffect } from "react";
import { useSearchParams } from "react-router";

import { isForbidden } from "./api";

/** The tabs of the Assortment app. `path` is relative to /assortment. */
export const TABS = [
  { key: "overview", path: "", label: "Overview" },
  { key: "bought-together", path: "bought-together", label: "Bought together" },
  { key: "recommendations", path: "recommendations", label: "Recommendations" },
  { key: "bundles", path: "bundles", label: "Bundles" },
  { key: "shelf", path: "shelf", label: "Shelf suggestions" },
  { key: "branches", path: "branches", label: "Branch comparison" },
  { key: "seasonal", path: "seasonal", label: "Seasonal" },
] as const;

export type TabKey = (typeof TABS)[number]["key"];

interface AssortmentContextValue {
  /** Tabs whose feature is turned off for the store (the API said 403). */
  hiddenTabs: ReadonlySet<TabKey>;
  hideTab: (tab: TabKey) => void;
}

export const AssortmentContext = createContext<AssortmentContextValue>({
  hiddenTabs: new Set(),
  hideTab: () => {},
});

/** The branch picked in the header (?branch=). Empty = all branches. */
export function useBranch(): string {
  const [params] = useSearchParams();
  return params.get("branch") ?? "";
}

/**
 * The frontend has no list of features per store. When a tab's data comes back with 403, the
 * feature is off: hide that tab and tell the page to show a short note instead.
 */
export function useFeatureGuard(tab: TabKey | null, error: unknown): boolean {
  const { hideTab } = useContext(AssortmentContext);
  const forbidden = isForbidden(error);
  useEffect(() => {
    if (forbidden && tab) hideTab(tab);
  }, [forbidden, hideTab, tab]);
  return forbidden;
}

export function useAssortment() {
  return useContext(AssortmentContext);
}
