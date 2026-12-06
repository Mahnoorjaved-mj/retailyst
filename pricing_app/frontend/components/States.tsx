import type { ReactNode } from "react";
import { Link } from "react-router";

import {
  Alert,
  Badge,
  EmptyState,
  ErrorState,
  LoadingState,
  Spinner,
  errorText,
} from "@shared/index";

import { isActive, isNotFound, useSummary } from "../api";
import { STATUS_LABELS } from "../format";
import type { RunStatus } from "../types";
import { RunButton } from "./RunButton";

const LINK_BUTTON =
  "inline-flex items-center rounded-md bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700";

export function RunStatusBadge({ status }: { status: RunStatus }) {
  const { label, tone } = STATUS_LABELS[status];
  return <Badge tone={tone}>{label}</Badge>;
}

export function NoSales() {
  return (
    <EmptyState
      title="Upload sales and products with cost prices first"
      message="Pricing compares what you sell a product for with what it costs you."
      action={
        <Link to="/data/upload" className={LINK_BUTTON}>
          Upload sales and products
        </Link>
      }
    />
  );
}

export function NotEnoughData({ note }: { note: string | null }) {
  return (
    <EmptyState
      title="Not enough data"
      message={
        note ??
        "We need at least 8 weeks of sales, and some products whose price changed a few times."
      }
      action={
        <Link to="/data/upload" className={LINK_BUTTON}>
          Upload more sales
        </Link>
      }
    />
  );
}

export function NoRunYet() {
  return (
    <EmptyState
      title="No pricing run yet"
      message="Run pricing to measure how sales react to price and to get price suggestions."
      action={<RunButton />}
    />
  );
}

export function RunGoing() {
  return (
    <EmptyState
      title="Pricing is running"
      message="Results show here when it is done. This page updates by itself."
      action={
        <span className="text-brand-600">
          <Spinner size="md" label="Pricing running" />
        </span>
      }
    />
  );
}

export function FeatureOff() {
  return (
    <EmptyState
      title="This feature is turned off for your store"
      message="Ask your Store Admin if you need it."
    />
  );
}

/** Error, "no run yet" (404) and "turned off" (403) for a page's own data. */
export function QueryProblem({
  error,
  forbidden,
  onRetry,
}: {
  error: Error;
  forbidden: boolean;
  onRetry: () => void;
}) {
  if (forbidden) return <FeatureOff />;
  if (isNotFound(error)) return <NoRunYet />;
  return <ErrorState message={errorText(error)} onRetry={onRetry} />;
}

/**
 * Shows the page only when there is something to show. `needsRun`: the page uses results of a
 * finished run (suggestions, price sensitivity); margins and cost alerts do not.
 */
export function PricingGate({ needsRun, children }: { needsRun: boolean; children: ReactNode }) {
  const summary = useSummary();
  if (summary.isPending) return <LoadingState />;
  if (summary.isError) {
    return <ErrorState message={errorText(summary.error)} onRetry={() => void summary.refetch()} />;
  }
  const data = summary.data;
  const last = data.last_run;
  if (!data.data_up_to) return <NoSales />;
  if (needsRun && !data.latest_done) {
    if (isActive(data.running) || isActive(last)) return <RunGoing />;
    if (last?.status === "not_enough_data") return <NotEnoughData note={last.error} />;
    return <NoRunYet />;
  }
  return (
    <div className="space-y-4">
      {needsRun && last?.status === "not_enough_data" && (
        <Alert tone="warning">
          The last run did not finish: {last.error ?? "not enough data."} The results below are from
          an earlier run.
        </Alert>
      )}
      {children}
    </div>
  );
}
