// Shapes of the Pricing API replies (pricing_app/backend/router.py).

export type RunStatus = "queued" | "running" | "done" | "not_enough_data" | "failed";

export interface Run {
  id: string;
  status: RunStatus;
  trigger: "manual" | "auto";
  started_at: string;
  finished_at: string | null;
  products_used: number;
  suggestions_made: number;
  rule_conflicts: number;
  /** The failure, or why there was not enough data. */
  error: string | null;
}

export interface MarginTotals {
  average_margin_pct: number | null;
  products: number;
  below_min_margin: number;
  negative: number;
  without_cost: number;
}

export type TaxMode = "inclusive" | "exclusive";

export interface Summary {
  data_up_to: string | null;
  period_days: number;
  min_weeks: number;
  min_price_levels: number;
  stale: boolean;
  running: Run | null;
  last_run: Run | null;
  latest_done: Run | null;
  min_margin_pct: number;
  tax_mode: TaxMode;
  currency: string;
  /** null when the feature is turned off or there are no sales. */
  margins: MarginTotals | null;
  open_cost_alerts: number | null;
  suggestions_waiting: number | null;
  accepted_waiting_export: number | null;
}

export type MarginStatus = "ok" | "low" | "negative" | "no_cost";

export interface MarginRow {
  product_id: string;
  name: string;
  sku: string | null;
  category: string | null;
  qty: number;
  revenue: number;
  net_revenue: number;
  cost_price: number | null;
  cost_total: number | null;
  profit: number | null;
  avg_price: number;
  margin_pct: number | null;
  status: MarginStatus;
}

export interface MarginPage {
  period_days: number;
  tax_mode: TaxMode;
  min_margin_pct: number;
  total: number;
  page: number;
  page_size: number;
  items: MarginRow[];
}

export interface MarginFilters {
  category: string;
  search: string;
  low_only: boolean;
  page: number;
}

export interface CategoryMargin {
  category: string;
  products: number;
  net_revenue: number;
  profit: number;
  margin_pct: number | null;
  status: MarginStatus;
}

export interface ProductRef {
  id: string;
  name: string;
  sku: string | null;
  category: string | null;
}

export interface ProductOption extends ProductRef {
  cost_price: number | null;
}

export interface CostAlert {
  id: string;
  product: ProductRef;
  old_cost: number;
  new_cost: number;
  change_pct: number;
  changed_on: string;
  current_price: number | null;
  price_to_keep_margin: number | null;
  created_at: string | null;
  resolved_at: string | null;
}

export type SuggestionStatus = "new" | "accepted" | "rejected" | "exported";
export type ElasticitySource = "own" | "category";

export interface Suggestion {
  id: string;
  run_id: string | null;
  product: ProductRef;
  current_price: number;
  cost: number;
  suggested_price: number;
  change_pct: number;
  elasticity: number;
  elasticity_source: ElasticitySource;
  reason: string;
  expected_qty_change_pct: number;
  /** Per week, without tax. */
  expected_profit_change: number;
  status: SuggestionStatus;
  decided_at: string | null;
  created_at: string | null;
}

export interface SuggestionPage {
  total: number;
  page: number;
  page_size: number;
  can_approve: boolean;
  items: Suggestion[];
}

export interface ElasticityValue {
  value: number;
  r2: number | null;
  points: number;
  source: ElasticitySource;
}

export interface ElasticityRow extends ElasticityValue {
  product: ProductRef;
}

export interface ElasticityList {
  run_id: string;
  items: ElasticityRow[];
}

export interface PricePoint {
  week_start: string;
  price: number;
  qty: number;
  promo: boolean;
}

export interface ProductElasticity {
  product: ProductRef;
  points: PricePoint[];
  elasticity: ElasticityValue | null;
  min_weeks: number;
  min_price_levels: number;
}

export type Rounding = "none" | "end_9" | "nearest_5" | "nearest_10";

export interface MaxPrice {
  product_id: string;
  name: string;
  sku: string | null;
  max_price: number;
}

export interface PriceRules {
  min_margin_pct: number;
  max_change_pct: number;
  rounding: Rounding;
  rounding_options: Rounding[];
  max_prices: MaxPrice[];
  tax_mode: TaxMode;
  gst_rate_pct: number;
  currency: string;
  can_edit: boolean;
  updated_at: string | null;
}

export interface RulesInput {
  min_margin_pct: number;
  max_change_pct: number;
  rounding: Rounding;
  max_prices: { product_id: string; max_price: number }[];
}
