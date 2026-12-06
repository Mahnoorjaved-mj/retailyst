import type { BadgeTone } from "@shared/index";

import type { ModelName, RunStatus, VelocityClass } from "./types";

/** A fraction as a percent: 0.284 -> "28.4%". */
export function pct(fraction: number, digits = 1): string {
  return `${Number((fraction * 100).toFixed(digits))}%`;
}

/** Forecast accuracy shown to users: 100% minus WAPE (never below 0). */
export function accuracy(wape: number | null | undefined): string {
  if (wape === null || wape === undefined) return "-";
  return pct(Math.max(0, 1 - wape), 0);
}

/** Units with up to one decimal: 12 -> "12", 2.345 -> "2.3". */
export function units(value: number | null | undefined): string {
  if (value === null || value === undefined) return "-";
  return Number(value.toFixed(1)).toLocaleString();
}

export function money(value: number | null | undefined, currency: string): string {
  if (value === null || value === undefined) return "-";
  return `${currency} ${Math.round(value).toLocaleString()}`;
}

export function coverText(days: number | null | undefined): string {
  if (days === null || days === undefined) return "No sales expected";
  if (days < 1) return "Less than 1 day";
  const whole = Math.floor(days);
  return whole === 1 ? "1 day" : `${whole.toLocaleString()} days`;
}

/** A plain date ("2026-11-30") in the viewer's format, without time zone shifts. */
export function dayLabel(day: string | null | undefined): string {
  if (!day) return "-";
  const [year, month, date] = day.slice(0, 10).split("-").map(Number);
  if (!year || !month || !date) return day;
  return new Date(year, month - 1, date).toLocaleDateString(undefined, { dateStyle: "medium" });
}

/** "2026-11-30" -> "30 Nov". */
export function shortDay(day: string): string {
  const [year, month, date] = day.slice(0, 10).split("-").map(Number);
  if (!year || !month || !date) return day;
  return new Date(year, month - 1, date).toLocaleDateString(undefined, {
    day: "numeric",
    month: "short",
  });
}

export const MODEL_LABELS: Record<ModelName | "mixed", string> = {
  naive: "Same day last week",
  ets: "ETS (Holt-Winters)",
  lightgbm: "LightGBM",
  mixed: "Different per branch",
};

export const STATUS_LABELS: Record<RunStatus, { label: string; tone: BadgeTone }> = {
  queued: { label: "Waiting", tone: "blue" },
  running: { label: "Running", tone: "blue" },
  done: { label: "Done", tone: "green" },
  not_enough_data: { label: "Not enough data", tone: "amber" },
  failed: { label: "Failed", tone: "red" },
};

export const VELOCITY_LABELS: Record<VelocityClass, { label: string; tone: BadgeTone }> = {
  fast: { label: "Fast", tone: "green" },
  middle: { label: "Middle", tone: "gray" },
  slow: { label: "Slow", tone: "amber" },
};
