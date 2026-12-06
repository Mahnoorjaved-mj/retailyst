import { createContext, useContext, useEffect } from "react";
import { useSearchParams } from "react-router";

import { isForbidden } from "./api";

/** The tabs of the Stock app. `path` is relative to /stock. */
export const TABS = [
  { key: "overview", path: "", label: "Overview" },
  { key: "forecast", path: "forecast", label: "Forecast" },
  { key: "reorder", path: "reorder", label: "Reorder list" },
  { key: "alerts", path: "alerts", label: "Alerts" },
  { key: "dead-stock", path: "dead-stock", label: "Dead stock" },
  { key: "velocity", path: "velocity", label: "Fast and slow" },
  { key: "settings", path: "settings", label: "Order settings" },
] as const;

export type TabKey = (typeof TABS)[number]["key"];

interface StockContextValue {
  /** Tabs whose feature is turned off for the store (the API said 403). */
  hiddenTabs: ReadonlySet<TabKey>;
  hideTab: (tab: TabKey) => void;
}

export const StockContext = createContext<StockContextValue>({
  hiddenTabs: new Set(),
  hideTab: () => {},
});

/** The branch picked in the header (?branch=). Empty = all your branches. */
export function useBranch(): string {
  const [params] = useSearchParams();
  return params.get("branch") ?? "";
}

/**
 * The frontend has no list of features per store. When a tab's data comes back with 403, the
 * feature is off: hide that tab and tell the page to show a short note instead.
 */
export function useFeatureGuard(tab: TabKey | null, error: unknown): boolean {
  const { hideTab } = useContext(StockContext);
  const forbidden = isForbidden(error);
  useEffect(() => {
    if (forbidden && tab) hideTab(tab);
  }, [forbidden, hideTab, tab]);
  return forbidden;
}
