import type { BadgeTone } from "@shared/index";

import type { MarginStatus, Rounding, RunStatus } from "./types";

/** A price or amount: "1,234" or "1,234.50", with the currency in front when given. */
export function money(value: number | null | undefined, currency = ""): string {
  if (value === null || value === undefined) return "-";
  const whole = Math.abs(value - Math.round(value)) < 0.005;
  const text = value.toLocaleString(undefined, {
    minimumFractionDigits: whole ? 0 : 2,
    maximumFractionDigits: whole ? 0 : 2,
  });
  return currency ? `${currency} ${text}` : text;
}

/** A percent number (already x100): 12.345 -> "12.3%". */
export function pct(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined) return "-";
  return `${Number(value.toFixed(digits))}%`;
}

/** With a sign: +3.0%, -2.5%. */
export function signedPct(value: number, digits = 1): string {
  const text = pct(Math.abs(value), digits);
  if (Math.abs(value) < 10 ** -digits / 2) return text;
  return value > 0 ? `+${text}` : `-${text}`;
}

export function signedMoney(value: number, currency = ""): string {
  const text = money(Math.abs(value), currency);
  if (Math.abs(value) < 0.005) return text;
  return value > 0 ? `+${text}` : `-${text}`;
}

/** A plain date ("2026-11-30") in the viewer's format, without time zone shifts. */
export function dayLabel(day: string | null | undefined): string {
  if (!day) return "-";
  const [year, month, date] = day.slice(0, 10).split("-").map(Number);
  if (!year || !month || !date) return day;
  return new Date(year, month - 1, date).toLocaleDateString(undefined, { dateStyle: "medium" });
}

export const STATUS_LABELS: Record<RunStatus, { label: string; tone: BadgeTone }> = {
  queued: { label: "Waiting", tone: "blue" },
  running: { label: "Running", tone: "blue" },
  done: { label: "Done", tone: "green" },
  not_enough_data: { label: "Not enough data", tone: "amber" },
  failed: { label: "Failed", tone: "red" },
};

export const MARGIN_LABELS: Record<MarginStatus, { label: string; tone: BadgeTone }> = {
  ok: { label: "OK", tone: "green" },
  low: { label: "Low", tone: "amber" },
  negative: { label: "Below cost", tone: "red" },
  no_cost: { label: "No cost price", tone: "gray" },
};

export const ROUNDING_LABELS: Record<Rounding, string> = {
  none: "No rounding",
  end_9: "Ends in 9 (for example 149, 159)",
  nearest_5: "Nearest 5 (for example 145, 150)",
  nearest_10: "Nearest 10 (for example 140, 150)",
};

/** Row colours for the margin tables. */
export function marginRowClass(status: MarginStatus): string {
  if (status === "negative") return "bg-red-50";
  if (status === "low") return "bg-amber-50";
  return "";
}

export function taxText(taxMode: "inclusive" | "exclusive", ratePct: number): string {
  return taxMode === "inclusive"
    ? `Your prices include sales tax. We take out ${ratePct}% GST before working out margins.`
    : "Your prices do not include sales tax. Margins use the price as it is.";
}
