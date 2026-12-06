import { Link } from "react-router";

import {
  Alert,
  Card,
  EmptyState,
  ErrorState,
  LoadingState,
  Table,
  errorText,
  formatDateTime,
} from "@shared/index";

import { isActive, useRuns, useSummary } from "../api";
import {
  AnalysisRunning,
  NoSales,
  NotEnoughDataAlert,
  RunStatusBadge,
} from "../components/AnalysisStates";
import { RunAnalysisForm } from "../components/RunAnalysisForm";
import { StatCard } from "../components/StatCard";
import { useBranch } from "../context";
import { dayLabel } from "../format";
import type { Rule, Run } from "../types";

const MODE_LABELS: Record<Run["mode"], string> = {
  strong: "Strong",
  medium: "Medium",
  all: "All",
  expert: "Expert",
};

function TopPairs({
  pairs,
  hasResults,
  search,
}: {
  pairs: Rule[];
  hasResults: boolean;
  search: string;
}) {
  if (!hasResults) {
    return (
      <EmptyState
        title="No analysis yet"
        message="Click Run analysis now to find products bought together."
      />
    );
  }
  if (pairs.length === 0) {
    return (
      <EmptyState
        title="No strong pairs yet"
        message="Try a longer period, or look at the All mode on the Bought together tab."
      />
    );
  }
  return (
    <>
      <ol className="divide-y divide-slate-100">
        {pairs.map((rule) => (
          <li key={rule.id} className="py-3 first:pt-0">
            <p className="text-sm text-slate-900">{rule.text}</p>
            <p className="mt-0.5 text-xs text-slate-500">
              Bought together in {rule.bills_count.toLocaleString()} bills
            </p>
          </li>
        ))}
      </ol>
      <Link
        to={{ pathname: "/assortment/bought-together", search }}
        className="mt-3 inline-block text-sm font-medium text-brand-700 hover:underline"
      >
        See all pairs
      </Link>
    </>
  );
}

function RecentRuns({ branch }: { branch: string }) {
  const runs = useRuns(branch);
  if (runs.isPending) return <LoadingState label="Loading runs..." />;
  if (runs.isError) {
    return <ErrorState message={errorText(runs.error)} onRetry={() => void runs.refetch()} />;
  }
  return (
    <Table
      caption="Recent runs"
      headers={["Started", "Period", "Mode", "Bills", "Pairs found", "Status", "Time taken"]}
      isEmpty={runs.data.length === 0}
      emptyMessage="No runs yet."
    >
      {runs.data.map((run) => (
        <tr key={run.id}>
          <td className="whitespace-nowrap">
            {formatDateTime(run.started_at)}
            {run.trigger === "auto" && <span className="ml-1 text-xs text-slate-500">(auto)</span>}
          </td>
          <td className="whitespace-nowrap">
            {dayLabel(run.period_start)} - {dayLabel(run.period_end)}
          </td>
          <td>{MODE_LABELS[run.mode] ?? run.mode}</td>
          <td className="tabular-nums">{run.bills_used.toLocaleString()}</td>
          <td className="tabular-nums">{run.rules_found.toLocaleString()}</td>
          <td>
            <RunStatusBadge status={run.status} />
            {run.status === "failed" && run.error && (
              <p className="mt-1 text-xs text-red-700">{run.error}</p>
            )}
          </td>
          <td className="tabular-nums">
            {run.seconds === null ? "-" : `${run.seconds.toFixed(1)} s`}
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
  if (!data.data_up_to) return <NoSales />;

  const last = data.last_run;
  const running = isActive(data.running) || isActive(last);
  const search = branch ? `?branch=${encodeURIComponent(branch)}` : "";

  return (
    <div className="space-y-6">
      {data.stale && data.latest_done && !running && (
        <Alert tone="info">
          New sales since the last run. Run the analysis again to include them.
        </Alert>
      )}
      {last?.status === "not_enough_data" && <NotEnoughDataAlert minBills={data.min_bills} />}
      {last?.status === "failed" && (
        <Alert tone="error">
          The last analysis failed.{last.error ? ` ${last.error}` : ""} Please try again.
        </Alert>
      )}

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Bills analysed"
          value={data.latest_done ? data.latest_done.bills_used.toLocaleString() : "-"}
        />
        <StatCard label="Strong pairs found" value={data.strong_pairs.toLocaleString()} />
        <StatCard
          label="Last run"
          value={last ? formatDateTime(last.finished_at ?? last.started_at) : "Never"}
          extra={last && <RunStatusBadge status={last.status} />}
        />
        <StatCard label="Data up to" value={dayLabel(data.data_up_to)} />
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card title="Top pairs" className="lg:col-span-2">
          {running && !data.latest_done ? (
            <AnalysisRunning />
          ) : (
            <TopPairs
              pairs={data.top_pairs}
              hasResults={data.latest_done !== null}
              search={search}
            />
          )}
        </Card>
        <Card title="Run the analysis">
          <p className="mb-3 text-sm text-slate-600">
            Looks at the bills in the period and finds products that are often bought together. It
            takes a minute or two.
          </p>
          <RunAnalysisForm branch={branch} />
        </Card>
      </div>

      <section>
        <h2 className="mb-3 text-base font-semibold text-slate-900">Recent runs</h2>
        <RecentRuns branch={branch} />
      </section>
    </div>
  );
}
