// Sample API replies for the Assortment tests.
import type { Product, Rule, RulePage, Run, Summary } from "../types";

export const TEA: Product = { id: "p-tea", name: "Tea", sku: "T1", category: "Drinks" };
export const SUGAR: Product = { id: "p-sugar", name: "Sugar", sku: "S1", category: "Baking" };
export const MILK: Product = { id: "p-milk", name: "Milk", sku: "M1", category: "Dairy" };

export const TEA_SUGAR: Rule = {
  id: "rule-1",
  antecedent: [TEA],
  consequent: [SUGAR],
  support: 0.031,
  confidence: 0.62,
  lift: 2.4,
  bills_count: 310,
  text: "62% of bills with Tea also have Sugar.",
};

export const TEA_MILK: Rule = {
  id: "rule-2",
  antecedent: [TEA],
  consequent: [MILK],
  support: 0.025,
  confidence: 0.48,
  lift: 1.8,
  bills_count: 250,
  text: "48% of bills with Tea also have Milk.",
};

export const DONE_RUN: Run = {
  id: "run-1",
  branch_id: null,
  period_start: "2026-09-01",
  period_end: "2026-11-30",
  mode: "all",
  min_support: 0.005,
  min_confidence: 0.2,
  min_lift: 1,
  bills_used: 1240,
  items_used: 180,
  rules_found: 42,
  trigger: "manual",
  status: "done",
  started_at: "2026-12-01T10:00:00Z",
  finished_at: "2026-12-01T10:01:00Z",
  seconds: 60,
  error: null,
};

export const SUMMARY: Summary = {
  min_bills: 500,
  data_up_to: "2026-11-30",
  stale: false,
  running: null,
  last_run: DONE_RUN,
  latest_done: DONE_RUN,
  strong_pairs: 12,
  top_pairs: [TEA_SUGAR, TEA_MILK],
};

export const BRANCHES = [
  { id: "b-1", code: "KHI", name: "Karachi" },
  { id: "b-2", code: "LHE", name: "Lahore" },
];

export function rulePage(items: Rule[]): RulePage {
  return {
    run_id: DONE_RUN.id,
    total: items.length,
    page: 1,
    page_size: 50,
    modes: {
      strong: { min_support: 0.02, min_confidence: 0.5, min_lift: 1.5 },
      medium: { min_support: 0.01, min_confidence: 0.3, min_lift: 1.2 },
      all: { min_support: 0.005, min_confidence: 0.2, min_lift: 1 },
    },
    items,
  };
}
