import { useCallback, useMemo, useState } from "react";
import { NavLink, Outlet } from "react-router";

import { PageHeader } from "@shared/index";

import { PricingContext, TABS, type TabKey } from "../context";
import { pricingApp } from "../routes";

function tabClass({ isActive }: { isActive: boolean }) {
  return `-mb-px border-b-2 px-4 py-2 text-sm font-medium whitespace-nowrap transition ${
    isActive
      ? "border-brand-600 text-brand-700"
      : "border-transparent text-slate-500 hover:border-slate-300 hover:text-slate-800"
  }`;
}

/** The Pricing app frame: name, tagline and tabs. Pages render below. */
export default function PricingLayout() {
  const [hiddenTabs, setHiddenTabs] = useState<ReadonlySet<TabKey>>(() => new Set());
  const hideTab = useCallback(
    (tab: TabKey) =>
      setHiddenTabs((current) => (current.has(tab) ? current : new Set(current).add(tab))),
    [],
  );
  const context = useMemo(() => ({ hiddenTabs, hideTab }), [hiddenTabs, hideTab]);

  return (
    <PricingContext value={context}>
      <PageHeader title={pricingApp.name} tagline={pricingApp.tagline} />
      <nav
        aria-label="Pricing"
        className="mb-6 flex gap-1 overflow-x-auto border-b border-slate-200"
      >
        {TABS.filter((tab) => !hiddenTabs.has(tab.key)).map((tab) => (
          <NavLink
            key={tab.key}
            to={tab.path ? `/pricing/${tab.path}` : "/pricing"}
            end
            className={tabClass}
          >
            {tab.label}
          </NavLink>
        ))}
      </nav>
      <Outlet />
    </PricingContext>
  );
}
