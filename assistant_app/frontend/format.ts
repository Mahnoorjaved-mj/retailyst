import type { DataUsed } from "./types";

const TOOL_LABELS: Record<string, string> = {
  sales_summary: "Sales summary",
  top_products: "Top products",
  bought_together: "Bought together",
  top_pairs: "Top pairs",
  top_bundles: "Bundles",
  product_forecast: "Demand forecast",
  reorder_list: "Reorder list",
  stock_out_soon: "Stock-out alerts",
  dead_stock: "Dead stock",
  margins: "Margins",
  low_margin_products: "Low margins",
  price_suggestions: "Price suggestions",
  cost_increases: "Cost increases",
};

const PERIOD_LABELS: Record<string, string> = {
  today: "today",
  yesterday: "yesterday",
  last_7_days: "last 7 days",
  last_30_days: "last 30 days",
  this_month: "this month",
};

/** "Sales summary (last 7 days, All branches)" */
export function dataUsedText(item: DataUsed): string {
  const label = TOOL_LABELS[item.tool] ?? item.tool;
  const parts = [item.period && (PERIOD_LABELS[item.period] ?? item.period), item.branch].filter(
    Boolean,
  );
  return parts.length ? `${label} (${parts.join(", ")})` : label;
}
