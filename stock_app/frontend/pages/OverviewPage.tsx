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
import { RunForecastButton } from "../components/RunForecastButton";
import { StatCard } from "../components/StatCard";
import {
  ForecastRunning,
  NoData,
  NoStockAlert,
  NotEnoughData,
  RunStatusBadge,
} from "../components/StockStates";
import { useBranch } from "../context";
import { MODEL_LABELS, accuracy, dayLabel, money, pct } from "../format";
import type { ModelName, Run } from "../types";

function modelsUsed(run: Run): string {
  const used = run.metrics.models_used ?? {};
  const parts = (Object.keys(used) as ModelName[])
    .filter((m) => (used[m] ?? 0) > 0)
    .map((m) => `${MODEL_LABELS[m]} ${used[m]}`);
  return parts.length ? parts.join(", ") : "-";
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
      headers={[
        "Started",
        "Status",
        "Products and branches",
        "Error (WAPE)",
        "Models used",
        "Time",
      ]}
      isEmpty={runs.data.length === 0}
      emptyMessage="No runs yet."
    >
      {runs.data.map((run) => (
        <tr key={run.id}>
          <td className="whitespace-nowrap">
            {formatDateTime(run.started_at)}
            {run.trigger === "auto" && <span className="ml-1 text-xs text-slate-500">(auto)</span>}
          </td>
          <td>
            <RunStatusBadge status={run.status} />
            {run.status === "failed" && run.error && (
              <p className="mt-1 text-xs text-red-700">{run.error}</p>
            )}
          </td>
          <td className="tabular-nums">{run.metrics.series?.toLocaleString() ?? "-"}</td>
          <td className="tabular-nums">
            {run.metrics.wape === null || run.metrics.wape === undefined
              ? "-"
              : pct(run.metrics.wape)}
          </td>
          <td className="text-xs">{run.status === "done" ? modelsUsed(run) : "-"}</td>
          <td className="tabular-nums">
            {run.metrics.total_seconds === undefined
              ? "-"
              : `${run.metrics.total_seconds.toFixed(0)} s`}
          </td>
        </tr>
      ))}
    </Table>
  );
}

export default function OverviewPage() {
  const branch = useBranch();
  const summary = useSummary(branch);

  if (summary.isPending) return <LoadingState />;
  if (summary.isError) {
    return <ErrorState message={errorText(summary.error)} onRetry={() => void summary.refetch()} />;
  }

  const data = summary.data;
  if (!data.data_up_to) return <NoData />;

  const last = data.last_run;
  const done = data.latest_done;
  const running = isActive(data.running) || isActive(last);
  const search = branch ? `?branch=${encodeURIComponent(branch)}` : "";

  return (
    <div className="space-y-6">
      {!data.has_stock && <NoStockAlert />}
      {data.stale && done && !running && (
        <Alert tone="info">
          New sales since the last forecast. It runs again tonight, or click Run forecast now.
        </Alert>
      )}
      {last?.status === "failed" && (
        <Alert tone="error">
          The last forecast failed.{last.error ? ` ${last.error}` : ""} Please try again.
        </Alert>
      )}

      {!done && last?.status === "not_enough_data" ? (
        <NotEnoughData minDays={data.min_days} />
      ) : !done && running ? (
        <ForecastRunning />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <StatCard
            label="Items to reorder"
            value={done ? data.items_to_reorder.toLocaleString() : "-"}
            extra={
              done && (
                <Link
                  to={{ pathname: "/stock/reorder", search }}
                  className="font-medium text-brand-700 hover:underline"
                >
                  See the reorder list
                </Link>
              )
            }
          />
          <StatCard
            label="Running out soon"
            value={done ? data.running_out_soon.toLocaleString() : "-"}
            extra={done && "Before the next delivery arrives"}
          />
          <StatCard
            label="Dead stock value"
            value={done ? money(data.dead_stock_value, data.currency) : "-"}
            extra={done && `${data.dead_stock_items.toLocaleString()} items with no sales`}
          />
          <StatCard
            label="Forecast accuracy"
            value={accuracy(data.forecast_wape)}
            extra={
              data.forecast_wape !== null
                ? `Average error ${pct(data.forecast_wape)} (WAPE) on the last 4 weeks`
                : done && "Needs 8 weeks of sales to measure"
            }
          />
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-3">
        <Card title="Last forecast" className="lg:col-span-2">
          <dl className="grid gap-3 text-sm sm:grid-cols-2">
            <div>
              <dt className="text-slate-500">Last run</dt>
              <dd className="mt-0.5 flex flex-wrap items-center gap-2 text-slate-900">
                {last ? formatDateTime(last.finished_at ?? last.started_at) : "Never"}
                {last && <RunStatusBadge status={last.status} />}
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">Sales data up to</dt>
              <dd className="mt-0.5 text-slate-900">{dayLabel(data.data_up_to)}</dd>
            </div>
            <div>
              <dt className="text-slate-500">Forecast from</dt>
              <dd className="mt-0.5 text-slate-900">{dayLabel(data.forecast_from)}</dd>
            </div>
            <div>
              <dt className="text-slate-500">Products and branches forecast</dt>
              <dd className="mt-0.5 text-slate-900">
                {done?.metrics.series?.toLocaleString() ?? "-"}
              </dd>
            </div>
          </dl>
        </Card>
        <Card title="Run the forecast">
          <p className="mb-3 text-sm text-slate-600">
            Forecasts the next 30 days for every product and branch and updates the reorder list. It
            also runs every night when there are new sales. It takes a few minutes.
          </p>
          <RunForecastButton />
        </Card>
      </div>

      <section>
        <h2 className="mb-3 text-base font-semibold text-slate-900">Recent runs</h2>
        <RecentRuns />
      </section>
    </div>
  );
}
