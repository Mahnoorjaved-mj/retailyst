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
import { RunForecastButton } from "./RunForecastButton";

const LINK_BUTTON =
  "inline-flex items-center rounded-md bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700";

export function RunStatusBadge({ status }: { status: RunStatus }) {
  const { label, tone } = STATUS_LABELS[status];
  return <Badge tone={tone}>{label}</Badge>;
}

export function NoData() {
  return (
    <EmptyState
      title="Upload sales and stock first"
      message="This app looks at your daily sales and your stock counts to forecast and plan orders."
      action={
        <Link to="/data/upload" className={LINK_BUTTON}>
          Upload sales and stock
        </Link>
      }
    />
  );
}

export function NoStockAlert() {
  return (
    <Alert tone="warning">
      No stock counts yet. The forecast works, but the reorder list and alerts need your stock on
      hand.{" "}
      <Link to="/data/upload" className="font-medium underline">
        Upload stock
      </Link>
    </Alert>
  );
}

export function NotEnoughData({ minDays }: { minDays: number }) {
  return (
    <EmptyState
      title="Not enough data"
      message={`We need at least ${minDays} days of sales to forecast. Upload more sales.`}
      action={
        <Link to="/data/upload" className={LINK_BUTTON}>
          Upload sales
        </Link>
      }
    />
  );
}

export function NoForecastYet() {
  return (
    <EmptyState
      title="No forecast yet"
      message="Run the forecast to see what to reorder."
      action={<RunForecastButton />}
    />
  );
}

export function ForecastRunning() {
  return (
    <EmptyState
      title="The forecast is running"
      message="Results show here when it is done. This page updates by itself."
      action={
        <span className="text-brand-600">
          <Spinner size="md" label="Forecast running" />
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

/** Error, "no forecast yet" (404) and "turned off" (403) for a page's own data. */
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
  if (isNotFound(error)) return <NoForecastYet />;
  return <ErrorState message={errorText(error)} onRetry={onRetry} />;
}

/**
 * Shows the page only when there is something to show: sales uploaded, and at least one
 * finished forecast. Otherwise it shows the right next step.
 */
export function ForecastGate({ branch, children }: { branch: string; children: ReactNode }) {
  const summary = useSummary(branch);
  if (summary.isPending) return <LoadingState />;
  if (summary.isError) {
    return <ErrorState message={errorText(summary.error)} onRetry={() => void summary.refetch()} />;
  }

  const data = summary.data;
  if (!data.data_up_to) return <NoData />;
  if (!data.latest_done) {
    if (isActive(data.running) || isActive(data.last_run)) return <ForecastRunning />;
    if (data.last_run?.status === "not_enough_data")
      return <NotEnoughData minDays={data.min_days} />;
    return <NoForecastYet />;
  }
  return <div className="space-y-4">{children}</div>;
}
