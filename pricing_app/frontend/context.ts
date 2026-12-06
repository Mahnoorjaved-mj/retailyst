import { createContext, useContext, useEffect } from "react";

import { isForbidden, useSummary } from "./api";

/** The tabs of the Pricing app. `path` is relative to /pricing. */
export const TABS = [
  { key: "overview", path: "", label: "Overview" },
  { key: "margins", path: "margins", label: "Margins" },
  { key: "cost-alerts", path: "cost-alerts", label: "Cost alerts" },
  { key: "suggestions", path: "suggestions", label: "Price suggestions" },
  { key: "sensitivity", path: "sensitivity", label: "Price vs sales" },
  { key: "rules", path: "rules", label: "Price rules and tax" },
] as const;

export type TabKey = (typeof TABS)[number]["key"];

interface PricingContextValue {
  /** Tabs whose feature is turned off for the store (the API said 403). */
  hiddenTabs: ReadonlySet<TabKey>;
  hideTab: (tab: TabKey) => void;
}

export const PricingContext = createContext<PricingContextValue>({
  hiddenTabs: new Set(),
  hideTab: () => {},
});

/**
 * The frontend has no list of features per store. When a tab's data comes back with 403, the
 * feature is off: hide that tab and tell the page to show a short note instead.
 */
export function useFeatureGuard(tab: TabKey | null, error: unknown): boolean {
  const { hideTab } = useContext(PricingContext);
  const forbidden = isForbidden(error);
  useEffect(() => {
    if (forbidden && tab) hideTab(tab);
  }, [forbidden, hideTab, tab]);
  return forbidden;
}

/** The store's currency code (from the summary), for example "PKR". */
export function useCurrency(): string {
  return useSummary().data?.currency ?? "";
}
