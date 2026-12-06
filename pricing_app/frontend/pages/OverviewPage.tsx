import { Link } from "react-router";

import {
  Alert,
  Card,
  ErrorState,
  LoadingState,
  Table,
  errorText,
  formatDateTime,
} from "@shared/index";

import { isActive, useRuns, useSummary } from "../api";
import { PosBanner } from "../components/PosBanner";
import { RunButton } from "../components/RunButton";
import { NoSales, RunStatusBadge } from "../components/States";
import { StatCard } from "../components/StatCard";
import { dayLabel, pct } from "../format";

const LINK = "text-sm font-medium text-brand-700 hover:underline";

function count(value: number | null | undefined): string {
  return value === null || value === undefined ? "-" : value.toLocaleString();
}

function RecentRuns() {
  const runs = useRuns();
  if (runs.isPending) return <LoadingState label="Loading runs..." />;
  if (runs.isError) {
    return <ErrorState message={errorText(runs.error)} onRetry={() => void runs.refetch()} />;
  }
  return (
    <Table
      caption="Recent runs"
      headers={["Started", "Products measured", "Suggestions", "Rule conflicts", "Status"]}
      isEmpty={runs.data.length === 0}
      emptyMessage="No runs yet."
    >
      {runs.data.map((run) => (
        <tr key={run.id}>
          <td className="whitespace-nowrap">
            {formatDateTime(run.started_at)}
            {run.trigger === "auto" && <span className="ml-1 text-xs text-slate-500">(auto)</span>}
          </td>
          <td className="tabular-nums">{run.products_used.toLocaleString()}</td>
          <td className="tabular-nums">{run.suggestions_made.toLocaleString()}</td>
          <td className="tabular-nums">{run.rule_conflicts.toLocaleString()}</td>
          <td>
            <RunStatusBadge status={run.status} />
            {run.error && run.status !== "done" && (
              <p className="mt-1 text-xs text-slate-600">{run.error}</p>
            )}
          </td>
        </tr>
      ))}
    </Table>
  );
}

export default function OverviewPage() {
  const summary = useSummary();

  if (summary.isPending) return <LoadingState />;
  if (summary.isError) {
    return <ErrorState message={errorText(summary.error)} onRetry={() => void summary.refetch()} />;
  }

  const data = summary.data;
  if (!data.data_up_to) return <NoSales />;

  const last = data.last_run;
  const running = isActive(data.running) || isActive(last);
  const margins = data.margins;

  return (
    <div className="space-y-6">
      <PosBanner />
      {data.stale && data.latest_done && !running && (
        <Alert tone="info">New sales since the last run. Run pricing again to include them.</Alert>
      )}
      {last?.status === "not_enough_data" && (
        <Alert tone="warning">
          The last run found not enough data. {last.error}{" "}
          <Link to="/data/upload" className="font-medium underline">
            Upload sales
          </Link>
        </Alert>
      )}
      {last?.status === "failed" && (
        <Alert tone="error">
          The last run failed.{last.error ? ` ${last.error}` : ""} Please try again.
        </Alert>
      )}

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Average margin"
          value={pct(margins?.average_margin_pct)}
          extra={
            <span className="text-xs text-slate-500">
              Last {data.period_days} days,{" "}
              {data.tax_mode === "inclusive" ? "without tax" : "prices as they are"}
            </span>
          }
        />
        <StatCard
          label="Products below your minimum margin"
          value={count(margins?.below_min_margin)}
          extra={
            margins ? (
              <span className="text-xs text-slate-500">
                Minimum {pct(data.min_margin_pct, 2)} · {count(margins.negative)} below cost
              </span>
            ) : undefined
          }
        />
        <StatCard
          label="Open cost alerts"
          value={count(data.open_cost_alerts)}
          extra={
            data.open_cost_alerts ? (
              <Link to="/pricing/cost-alerts" className={LINK}>
                See cost alerts
              </Link>
            ) : undefined
          }
        />
        <StatCard
          label="Suggestions waiting"
          value={count(data.suggestions_waiting)}
          extra={
            data.accepted_waiting_export ? (
              <span className="text-xs text-slate-500">
                {data.accepted_waiting_export} accepted, not exported yet
              </span>
            ) : undefined
          }
        />
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card title="Last run" className="lg:col-span-2">
          {last ? (
            <dl className="grid gap-3 text-sm sm:grid-cols-3">
              <div>
                <dt className="text-slate-500">When</dt>
                <dd className="text-slate-900">
                  {formatDateTime(last.finished_at ?? last.started_at)}
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">Status</dt>
                <dd>
                  <RunStatusBadge status={last.status} />
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">Sales up to</dt>
                <dd className="text-slate-900">{dayLabel(data.data_up_to)}</dd>
              </div>
            </dl>
          ) : (
            <p className="text-sm text-slate-600">
              No run yet. Sales up to {dayLabel(data.data_up_to)}.
            </p>
          )}
          {data.suggestions_waiting ? (
            <Link to="/pricing/suggestions" className={`${LINK} mt-4 inline-block`}>
              Review price suggestions
            </Link>
          ) : null}
        </Card>
        <Card title="Run pricing">
          <p className="mb-3 text-sm text-slate-600">
            Checks cost changes, measures how sales react to price (up to the last 2 years of weekly
            sales) and makes price suggestions inside your rules. It runs by itself every hour after
            new sales.
          </p>
          <RunButton />
        </Card>
      </div>

      <section>
        <h2 className="mb-3 text-base font-semibold text-slate-900">Recent runs</h2>
        <RecentRuns />
      </section>
    </div>
  );
}
