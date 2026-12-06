// Sample API replies for the Pricing tests.
import type { Run, Suggestion, SuggestionPage, Summary } from "../types";

export const DONE_RUN: Run = {
  id: "run-1",
  status: "done",
  trigger: "manual",
  started_at: "2026-12-01T10:00:00Z",
  finished_at: "2026-12-01T10:00:20Z",
  products_used: 120,
  suggestions_made: 14,
  rule_conflicts: 3,
  error: null,
};

export const SUMMARY: Summary = {
  data_up_to: "2026-11-30",
  period_days: 90,
  min_weeks: 8,
  min_price_levels: 4,
  stale: false,
  running: null,
  last_run: DONE_RUN,
  latest_done: DONE_RUN,
  min_margin_pct: 10,
  tax_mode: "inclusive",
  currency: "PKR",
  margins: {
    average_margin_pct: 18.4,
    products: 250,
    below_min_margin: 7,
    negative: 2,
    without_cost: 5,
  },
  open_cost_alerts: 3,
  suggestions_waiting: 14,
  accepted_waiting_export: 0,
};

export const TEA: Suggestion = {
  id: "s-tea",
  run_id: "run-1",
  product: { id: "p-tea", name: "Tapal Tea 950g", sku: "SKU-TEA", category: "Tea" },
  current_price: 500,
  cost: 300,
  suggested_price: 515,
  change_pct: 3,
  elasticity: -0.42,
  elasticity_source: "own",
  reason: "Sales of this product hardly change with price (elasticity -0.42).",
  expected_qty_change_pct: -1.23,
  expected_profit_change: 210.5,
  status: "new",
  decided_at: null,
  created_at: "2026-12-01T10:00:20Z",
};

export const CHIPS: Suggestion = {
  ...TEA,
  id: "s-chips",
  product: { id: "p-chips", name: "Lays Masala 50g", sku: "SKU-CHIPS", category: "Snacks" },
  current_price: 100,
  cost: 70,
  suggested_price: 109,
  change_pct: 9,
  elasticity: -1.8,
  elasticity_source: "category",
  reason: "Sales of this product react strongly to price (elasticity -1.80).",
  expected_qty_change_pct: -14.4,
  expected_profit_change: 35,
};

export function suggestionPage(items: Suggestion[], canApprove = true): SuggestionPage {
  return { total: items.length, page: 1, page_size: 50, can_approve: canApprove, items };
}
