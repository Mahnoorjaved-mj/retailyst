import type { BadgeTone } from "@shared/index";

import type { ListMode, Period, Product, RunStatus, Thresholds } from "./types";

/** A fraction as a percent: 0.025 -> "2.5%". */
export function pct(fraction: number, digits = 1): string {
  return `${Number((fraction * 100).toFixed(digits))}%`;
}

export function productNames(products: Product[]): string {
  return products.map((p) => p.name).join(" + ");
}

/** Lift in plain words: 2.4 -> "2.4 times more often than chance". */
export function liftText(lift: number): string {
  return `${lift.toFixed(1)} times more often than chance`;
}

/** A plain date ("2026-11-30") in the viewer's format, without time zone shifts. */
export function dayLabel(day: string | null | undefined): string {
  if (!day) return "-";
  const [year, month, date] = day.slice(0, 10).split("-").map(Number);
  if (!year || !month || !date) return day;
  return new Date(year, month - 1, date).toLocaleDateString(undefined, { dateStyle: "medium" });
}

/** "2026-09" -> "Sep 2026". */
export function monthLabel(month: string): string {
  const [year, m] = month.split("-").map(Number);
  if (!year || !m) return month;
  return new Date(year, m - 1, 1).toLocaleDateString(undefined, {
    month: "short",
    year: "numeric",
  });
}

export const STATUS_LABELS: Record<RunStatus, { label: string; tone: BadgeTone }> = {
  queued: { label: "Waiting", tone: "blue" },
  running: { label: "Running", tone: "blue" },
  done: { label: "Done", tone: "green" },
  not_enough_data: { label: "Not enough data", tone: "amber" },
  failed: { label: "Failed", tone: "red" },
};

export const PERIOD_OPTIONS: { value: Period; label: string }[] = [
  { value: "30d", label: "Last 30 days" },
  { value: "90d", label: "Last 90 days" },
  { value: "365d", label: "Last 365 days" },
];

/** The three modes users pick from. The API sends the same values in RulePage.modes. */
export const MODES: Record<ListMode, Thresholds & { label: string }> = {
  strong: { label: "Strong", min_support: 0.02, min_confidence: 0.5, min_lift: 1.5 },
  medium: { label: "Medium", min_support: 0.01, min_confidence: 0.3, min_lift: 1.2 },
  all: { label: "All", min_support: 0.005, min_confidence: 0.2, min_lift: 1.0 },
};

export function modeDescription(t: Thresholds): string {
  return `In at least ${pct(t.min_support)} of bills, ${pct(t.min_confidence, 0)} confidence, lift ${t.min_lift.toFixed(1)} or more`;
}
