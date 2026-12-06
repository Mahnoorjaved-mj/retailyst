// Sample API replies for the Stock tests.
import type { ReorderItem, ReorderPage, Run, Summary } from "../types";

export const DONE_RUN: Run = {
  id: "run-1",
  model: "auto",
  horizon_days: 30,
  status: "done",
  trigger: "manual",
  started_at: "2026-12-01T10:00:00Z",
  finished_at: "2026-12-01T10:03:00Z",
  metrics: {
    series: 900,
    wape: 0.42,
    models_used: { naive: 120, ets: 380, lightgbm: 400 },
    forecast_from: "2026-12-01",
    total_seconds: 180,
  },
  error: null,
};

export const SUMMARY: Summary = {
  data_up_to: "2026-11-30",
  has_stock: true,
  stale: false,
  min_days: 28,
  running: null,
  last_run: DONE_RUN,
  latest_done: DONE_RUN,
  items_to_reorder: 37,
  running_out_soon: 12,
  dead_stock_items: 5,
  dead_stock_value: 48250,
  currency: "PKR",
  forecast_wape: 0.42,
  forecast_from: "2026-12-01",
};

export const BRANCHES = [
  { id: "b-1", code: "KHI", name: "Karachi" },
  { id: "b-2", code: "LHE", name: "Lahore" },
];

export const MILK_ITEM: ReorderItem = {
  product: { id: "p-milk", name: "Milk 1L", sku: "M1", category: "Dairy" },
  branch: BRANCHES[0],
  stock_on_hand: 120,
  daily_forecast: 60,
  delivery_days: 3,
  forecast_during_delivery: 180,
  safety_stock: 120,
  reorder_qty: 180,
  days_of_cover: 2,
  reason: "2 days of stock left, delivery takes 3 days",
};

export const BREAD_ITEM: ReorderItem = {
  product: { id: "p-bread", name: "Bread", sku: "B1", category: "Bakery" },
  branch: BRANCHES[1],
  stock_on_hand: 0,
  daily_forecast: 4,
  delivery_days: 3,
  forecast_during_delivery: 12,
  safety_stock: 8,
  reorder_qty: 20,
  days_of_cover: 0,
  reason: "Out of stock, delivery takes 3 days",
};

export function reorderPage(items: ReorderItem[]): ReorderPage {
  return {
    run_id: DONE_RUN.id,
    total: items.length,
    page: 1,
    page_size: 50,
    categories: ["Bakery", "Dairy"],
    items,
  };
}
