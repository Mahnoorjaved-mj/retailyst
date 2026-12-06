import { useCallback, useMemo, useState } from "react";
import { NavLink, Outlet, useSearchParams } from "react-router";

import { PageHeader, Select } from "@shared/index";

import { useBranches } from "../api";
import { StockContext, TABS, useBranch, type TabKey } from "../context";
import { stockApp } from "../routes";

function BranchPicker() {
  const branch = useBranch();
  const [, setParams] = useSearchParams();
  const branches = useBranches();
  const options = [
    { value: "", label: "All branches" },
    ...(branches.data ?? []).map((b) => ({ value: b.id, label: `${b.name} (${b.code})` })),
  ];

  return (
    <Select
      label="Branch"
      hideLabel
      className="w-56"
      options={options}
      value={branch}
      disabled={branches.isPending}
      onChange={(event) => {
        const value = event.target.value;
        setParams(
          (current) => {
            const next = new URLSearchParams(current);
            if (value) next.set("branch", value);
            else next.delete("branch");
            return next;
          },
          { replace: true },
        );
      }}
    />
  );
}

function tabClass({ isActive }: { isActive: boolean }) {
  return `-mb-px border-b-2 px-4 py-2 text-sm font-medium whitespace-nowrap transition ${
    isActive
      ? "border-brand-600 text-brand-700"
      : "border-transparent text-slate-500 hover:border-slate-300 hover:text-slate-800"
  }`;
}

/** The Stock app frame: name, tagline, branch picker and tabs. Pages render below. */
export default function StockLayout() {
  const [hiddenTabs, setHiddenTabs] = useState<ReadonlySet<TabKey>>(() => new Set());
  const hideTab = useCallback(
    (tab: TabKey) =>
      setHiddenTabs((current) => (current.has(tab) ? current : new Set(current).add(tab))),
    [],
  );
  const context = useMemo(() => ({ hiddenTabs, hideTab }), [hiddenTabs, hideTab]);
  const branch = useBranch();
  const search = branch ? `?branch=${encodeURIComponent(branch)}` : "";

  return (
    <StockContext value={context}>
      <PageHeader title={stockApp.name} tagline={stockApp.tagline} actions={<BranchPicker />} />
      <nav aria-label="Stock" className="mb-6 flex gap-1 overflow-x-auto border-b border-slate-200">
        {TABS.filter((tab) => !hiddenTabs.has(tab.key)).map((tab) => (
          <NavLink
            key={tab.key}
            to={{ pathname: tab.path ? `/stock/${tab.path}` : "/stock", search }}
            end
            className={tabClass}
          >
            {tab.label}
          </NavLink>
        ))}
      </nav>
      <Outlet />
    </StockContext>
  );
}
