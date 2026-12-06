import { useState } from "react";
import { Link } from "react-router";

import {
  Badge,
  Card,
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  Select,
} from "@shared/index";

import { useHome, useMyBranches, type HomeAction, type SalesNumbers } from "../api/home";
import { APPS } from "../apps";
import { useMe } from "../auth/AuthProvider";

const APP_NAMES: Record<HomeAction["app"], string> = {
  assortment: "Assortment",
  stock: "Stock",
  pricing: "Pricing",
};
const APP_TONES: Record<HomeAction["app"], "blue" | "amber" | "green"> = {
  assortment: "blue",
  stock: "amber",
  pricing: "green",
};

function money(value: number, currency: string): string {
  return `${currency} ${value.toLocaleString("en-PK", { maximumFractionDigits: 0 })}`;
}

function NumberCard({ label, value, note }: { label: string; value: string; note?: string }) {
  return (
    <Card>
      <p className="text-sm text-slate-500">{label}</p>
      <p className="mt-1 text-2xl font-semibold text-slate-900">{value}</p>
      {note && <p className="mt-1 text-xs text-slate-500">{note}</p>}
    </Card>
  );
}

function salesNote(period: SalesNumbers, currency: string): string {
  return `${period.bills.toLocaleString()} bills · average ${money(period.average_bill, currency)}`;
}

export default function HomePage() {
  const me = useMe();
  const storeUser = me.role !== "super_admin";
  const [branchId, setBranchId] = useState<string | null>(null);
  const home = useHome(branchId, storeUser);
  const branches = useMyBranches(storeUser);

  if (!storeUser) {
    return (
      <>
        <PageHeader title={`Welcome, ${me.full_name}`} description="You look after all stores." />
        <Link to="/admin/stores" className="group block max-w-sm">
          <Card className="transition group-hover:border-brand-500">
            <h2 className="mb-1 font-semibold text-slate-900">Stores</h2>
            <p className="text-sm text-slate-600">
              Create stores, turn apps on or off and invite Store Admins.
            </p>
          </Card>
        </Link>
      </>
    );
  }

  const apps = APPS.filter((app) => me.apps.includes(app.key));
  const branchOptions = [
    { value: "", label: "All my branches" },
    ...(branches.data ?? []).map((b) => ({ value: b.id, label: `${b.name} (${b.code})` })),
  ];

  return (
    <>
      <PageHeader
        title={`Welcome, ${me.full_name}`}
        description={home.data ? `${home.data.store_name} – today at a glance` : undefined}
        actions={
          (branches.data?.length ?? 0) > 1 ? (
            <Select
              label="Branch"
              options={branchOptions}
              value={branchId ?? ""}
              onChange={(e) => setBranchId(e.target.value || null)}
            />
          ) : undefined
        }
      />

      {home.isPending && <LoadingState />}
      {home.isError && <ErrorState message={home.error.message} onRetry={home.refetch} />}
      {home.isSuccess && (
        <>
          <div className="mb-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <NumberCard
              label="Sales today"
              value={money(home.data.today.sales, home.data.currency)}
              note={salesNote(home.data.today, home.data.currency)}
            />
            <NumberCard
              label="Sales this week"
              value={money(home.data.this_week.sales, home.data.currency)}
              note="Last 7 days, refunds taken off"
            />
            <NumberCard
              label="Compared with last week"
              value={
                home.data.week_change_pct === null
                  ? "–"
                  : `${home.data.week_change_pct > 0 ? "+" : ""}${home.data.week_change_pct}%`
              }
              note={`Last week: ${money(home.data.last_week.sales, home.data.currency)}`}
            />
            <NumberCard
              label="Bills this week"
              value={home.data.this_week.bills.toLocaleString()}
              note={`Average bill ${money(home.data.this_week.average_bill, home.data.currency)}`}
            />
          </div>
          {home.data.data_up_to && (
            <p className="mb-4 text-xs text-slate-500">Sales data up to {home.data.data_up_to}.</p>
          )}

          <h2 className="mb-3 text-lg font-semibold text-slate-900">Today&apos;s top actions</h2>
          {home.data.actions.length === 0 ? (
            <EmptyState
              title="Nothing to do right now"
              message="Actions from Stock, Pricing and Assortment appear here after their analyses run."
            />
          ) : (
            <ul className="mb-8 space-y-3">
              {home.data.actions.map((action) => (
                <li key={action.kind}>
                  <Link to={action.link} className="group block">
                    <Card className="transition group-hover:border-brand-500">
                      <div className="flex flex-wrap items-center gap-3">
                        <Badge tone={APP_TONES[action.app]}>{APP_NAMES[action.app]}</Badge>
                        <span className="font-medium text-slate-900">{action.title}</span>
                      </div>
                      {action.detail && (
                        <p className="mt-1 text-sm text-slate-600">{action.detail}</p>
                      )}
                    </Card>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </>
      )}

      {apps.length > 0 && (
        <>
          <h2 className="mb-3 text-lg font-semibold text-slate-900">Your apps</h2>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {apps.map((app) => (
              <Link key={app.key} to={app.path} className="group">
                <Card className="h-full transition group-hover:border-brand-500">
                  <h3 className="font-semibold text-slate-900">{app.name}</h3>
                  <p className="text-sm text-slate-500">{app.tagline}</p>
                </Card>
              </Link>
            ))}
          </div>
        </>
      )}
    </>
  );
}
