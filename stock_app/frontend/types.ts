// Shapes of the Stock API (/api/v1/stock). WAPE is a fraction (0.28 = 28%).

export type RunStatus = "queued" | "running" | "done" | "not_enough_data" | "failed";
export type ModelName = "naive" | "ets" | "lightgbm";
export type Confidence = "normal" | "low";
export type VelocityClass = "fast" | "middle" | "slow";

export interface ModelScore {
  wape: number | null;
  mae: number;
}

export interface RunMetrics {
  series?: number;
  days?: number;
  wape?: number | null;
  mean_series_wape?: number | null;
  backtest?: Partial<Record<ModelName | "chosen", ModelScore>>;
  models_used?: Partial<Record<ModelName, number>>;
  low_confidence?: number;
  data_up_to?: string;
  forecast_from?: string;
  to_reorder?: number;
  stock_out_soon?: number;
  dead_stock?: number;
  total_seconds?: number;
  note?: string;
}

export interface Run {
  id: string;
  model: string;
  horizon_days: number;
  status: RunStatus;
  trigger: "manual" | "auto";
  started_at: string;
  finished_at: string | null;
  metrics: RunMetrics;
  error: string | null;
}

export interface Summary {
  data_up_to: string | null;
  has_stock: boolean;
  stale: boolean;
  min_days: number;
  running: Run | null;
  last_run: Run | null;
  latest_done: Run | null;
  items_to_reorder: number;
  running_out_soon: number;
  dead_stock_items: number;
  dead_stock_value: number;
  currency: string;
  forecast_wape: number | null;
  forecast_from: string | null;
}

export interface Product {
  id: string;
  name: string;
  sku: string | null;
  category: string | null;
  cost_price?: number | null;
}

export interface StockBranch {
  id: string;
  code: string;
  name: string;
}

export interface ReorderItem {
  product: Product | null;
  branch: StockBranch | null;
  stock_on_hand: number;
  daily_forecast: number;
  delivery_days: number;
  forecast_during_delivery: number;
  safety_stock: number;
  reorder_qty: number;
  days_of_cover: number | null;
  reason: string;
}

export interface ReorderFilters {
  category?: string;
  search?: string;
  show_all?: boolean;
  page: number;
  page_size: number;
}

export interface ReorderPage {
  run_id: string;
  total: number;
  page: number;
  page_size: number;
  categories: string[];
  items: ReorderItem[];
}

export interface StockOutAlert {
  id: string;
  kind: "stock_out_soon";
  product: Product | null;
  branch: StockBranch | null;
  created_at: string | null;
  stock: number;
  days_of_cover: number | null;
  delivery_days: number;
  daily_forecast: number;
  reorder_qty: number;
  reason: string;
}

export interface DeadStockItem {
  id: string;
  kind: "dead_stock";
  product: Product | null;
  branch: StockBranch | null;
  created_at: string | null;
  stock: number;
  last_sale: string | null;
  days_without_sales: number | null;
  cost_price: number | null;
  money_stuck: number | null;
}

export interface DeadStock {
  days: number;
  currency: string;
  total_value: number;
  items: DeadStockItem[];
}

export interface VelocityItem {
  product: Product | null;
  units_per_day: number;
  sales_per_day: number;
  class: VelocityClass;
}

export interface Velocity {
  days: number;
  counts: Record<VelocityClass, number>;
  items: VelocityItem[];
}

export interface ForecastPoint {
  date: string;
  value: number;
  low: number;
  high: number;
}

export interface BranchModel {
  branch_id: string;
  branch: StockBranch | null;
  model: ModelName;
  wape: number | null;
  confidence: Confidence;
}

export interface ProductForecast {
  product: Product;
  history: { date: string; value: number }[];
  forecast: ForecastPoint[];
  branches: BranchModel[];
  model: ModelName | "mixed" | null;
  wape: number | null;
  confidence: Confidence;
  total: number;
}

export interface SettingRule {
  id?: string;
  level: "category" | "product";
  category: string | null;
  product: Product | null;
  delivery_days: number;
  safety_days: number | null;
  safety_qty: number | null;
}

export interface OrderSettings {
  delivery_days: number;
  safety_days: number;
  is_default: boolean;
  can_edit: boolean;
  rules: SettingRule[];
  categories: string[];
  dead_stock_days: number;
  horizon_days: number;
  low_confidence_days: number;
}

export interface SettingRuleInput {
  level: "category" | "product";
  category?: string | null;
  product_id?: string | null;
  delivery_days: number;
  safety_days?: number | null;
  safety_qty?: number | null;
}

export interface OrderSettingsInput {
  delivery_days: number;
  safety_days: number;
  rules: SettingRuleInput[];
}
