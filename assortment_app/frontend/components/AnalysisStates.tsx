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
import { RunAnalysisForm } from "./RunAnalysisForm";

const LINK_BUTTON =
  "inline-flex items-center rounded-md bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700";

export function RunStatusBadge({ status }: { status: RunStatus }) {
  const { label, tone } = STATUS_LABELS[status];
  return <Badge tone={tone}>{label}</Badge>;
}

export function NoSales() {
  return (
    <EmptyState
      title="Upload sales first"
      message="This app looks at your bills to find products bought together."
      action={
        <Link to="/data/upload" className={LINK_BUTTON}>
          Upload sales
        </Link>
      }
    />
  );
}

export function NotEnoughData({ minBills }: { minBills: number }) {
  return (
    <EmptyState
      title="Not enough data"
      message={`We need at least ${minBills.toLocaleString()} bills in the period. Upload more sales.`}
      action={
        <Link to="/data/upload" className={LINK_BUTTON}>
          Upload sales
        </Link>
      }
    />
  );
}

export function NotEnoughDataAlert({ minBills }: { minBills: number }) {
  return (
    <Alert tone="warning">
      The last analysis did not run: we need at least {minBills.toLocaleString()} bills in the
      period. Upload more sales or pick a longer period.{" "}
      <Link to="/data/upload" className="font-medium underline">
        Upload sales
      </Link>
    </Alert>
  );
}

export function NoAnalysisYet({ branch }: { branch: string }) {
  return (
    <EmptyState
      title="No analysis yet"
      message="Run the analysis to find products that are bought together."
      action={<RunAnalysisForm branch={branch} />}
    />
  );
}

export function AnalysisRunning() {
  return (
    <EmptyState
      title="The analysis is running"
      message="Results show here when it is done. This page updates by itself."
      action={
        <span className="text-brand-600">
          <Spinner size="md" label="Analysis running" />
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

/** Loading, error, "no analysis yet" (404) and "turned off" (403) for a page's own data. */
export function QueryProblem({
  error,
  forbidden,
  branch,
  onRetry,
}: {
  error: Error;
  forbidden: boolean;
  branch: string;
  onRetry: () => void;
}) {
  if (forbidden) return <FeatureOff />;
  if (isNotFound(error)) return <NoAnalysisYet branch={branch} />;
  return <ErrorState message={errorText(error)} onRetry={onRetry} />;
}

/**
 * Shows the page only when there is something to show: sales uploaded, and at least one
 * finished analysis. Otherwise it shows the right next step.
 */
export function AnalysisGate({ branch, children }: { branch: string; children: ReactNode }) {
  const summary = useSummary(branch);
  if (summary.isPending) return <LoadingState />;
  if (summary.isError) {
    return <ErrorState message={errorText(summary.error)} onRetry={() => void summary.refetch()} />;
  }

  const data = summary.data;
  const lastStatus = data.last_run?.status;
  if (!data.data_up_to) return <NoSales />;
  if (!data.latest_done) {
    if (isActive(data.running) || isActive(data.last_run)) return <AnalysisRunning />;
    if (lastStatus === "not_enough_data") return <NotEnoughData minBills={data.min_bills} />;
    return <NoAnalysisYet branch={branch} />;
  }
  return (
    <div className="space-y-4">
      {lastStatus === "not_enough_data" && <NotEnoughDataAlert minBills={data.min_bills} />}
      {children}
    </div>
  );
}
