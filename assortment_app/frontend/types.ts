// Shapes of the Assortment API (/api/v1/assortment). Fractions are 0-1 (0.02 = 2%).

export type RunStatus = "queued" | "running" | "done" | "not_enough_data" | "failed";
export type RunMode = "strong" | "medium" | "all" | "expert";
export type ListMode = Exclude<RunMode, "expert">;
export type Period = "30d" | "90d" | "365d" | "custom";
export type RuleSort = "lift" | "confidence" | "support";

export interface Run {
  id: string;
  branch_id: string | null;
  period_start: string;
  period_end: string;
  mode: RunMode;
  min_support: number;
  min_confidence: number;
  min_lift: number;
  bills_used: number;
  items_used: number;
  rules_found: number;
  trigger: "manual" | "auto";
  status: RunStatus;
  started_at: string;
  finished_at: string | null;
  seconds: number | null;
  error: string | null;
}

export interface RunInput {
  period: Period;
  start?: string;
  end?: string;
  branch_id?: string | null;
  mode: RunMode;
  min_support?: number;
  min_confidence?: number;
  min_lift?: number;
}

export interface Product {
  id: string;
  name: string;
  sku: string | null;
  category: string | null;
}

export interface Rule {
  id: string;
  antecedent: Product[];
  consequent: Product[];
  support: number;
  confidence: number;
  lift: number;
  bills_count: number;
  /** Plain-language meaning, for example "62% of bills with Tea also have Sugar." */
  text: string;
}

export interface Summary {
  min_bills: number;
  data_up_to: string | null;
  stale: boolean;
  running: Run | null;
  last_run: Run | null;
  latest_done: Run | null;
  strong_pairs: number;
  top_pairs: Rule[];
}

export interface Thresholds {
  min_support: number;
  min_confidence: number;
  min_lift: number;
}

export interface RuleFilters {
  mode?: ListMode;
  product_id?: string;
  category?: string;
  min_lift?: number;
  sort: RuleSort;
  page: number;
  page_size: number;
}

export interface RulePage {
  run_id: string;
  total: number;
  page: number;
  page_size: number;
  modes: Record<ListMode, Thresholds>;
  items: Rule[];
}

export interface Recommendations {
  product: Product;
  items: Rule[];
}

export interface Bundle {
  id: string;
  products: Product[];
  support: number;
  lift: number;
  bills_count: number;
  text: string;
}

export interface ShelfSuggestion {
  product: Product;
  place_near: Product;
  confidence: number;
  lift: number;
  bills_count: number;
  text: string;
}

export interface PairMetrics {
  bills: number;
  bills_together: number;
  support: number;
  confidence: number;
  lift: number;
}

export interface BranchRow extends PairMetrics {
  branch_id: string;
  code: string;
  name: string;
}

export interface PairOption {
  key: string;
  a: Product;
  b: Product;
}

export interface BranchComparison {
  product_a: Product | null;
  product_b: Product | null;
  branches: BranchRow[];
  pairs: PairOption[];
}

export interface SeasonalPoint extends PairMetrics {
  month: string;
}

export interface SeasonalSeries {
  product_a: Product;
  product_b: Product;
  points: SeasonalPoint[];
}

export interface Seasonal {
  enough_months: boolean;
  months: string[];
  series: SeasonalSeries[];
}

export interface AssortmentBranch {
  id: string;
  code: string;
  name: string;
}
