import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, ApiError, queryString } from "@shared/index";

import type {
  AssortmentBranch,
  BranchComparison,
  Bundle,
  Product,
  Recommendations,
  RuleFilters,
  RulePage,
  Run,
  RunInput,
  Seasonal,
  ShelfSuggestion,
  Summary,
} from "./types";

const BASE = "/api/v1/assortment";
const POLL_MS = 2000;

export const assortmentKeys = {
  all: ["assortment"] as const,
  summary: (branch: string) => ["assortment", "summary", branch] as const,
  branches: ["assortment", "branches"] as const,
  runs: (branch: string) => ["assortment", "runs", branch] as const,
  latestRun: (branch: string) => ["assortment", "latest-run", branch] as const,
  rules: (branch: string, filters: RuleFilters) =>
    ["assortment", "rules", branch, filters] as const,
  products: (search: string) => ["assortment", "products", search] as const,
  recommendations: (productId: string, branch: string) =>
    ["assortment", "recommendations", productId, branch] as const,
  bundles: (branch: string) => ["assortment", "bundles", branch] as const,
  shelf: (branch: string) => ["assortment", "shelf", branch] as const,
  branchComparison: (pair: string) => ["assortment", "branch-comparison", pair] as const,
  seasonal: (branch: string) => ["assortment", "seasonal", branch] as const,
};

/** True while a run waits or works. */
export function isActive(run: Run | null | undefined): boolean {
  return run?.status === "queued" || run?.status === "running";
}

function runInProgress(summary: Summary | undefined): boolean {
  return Boolean(summary && (isActive(summary.running) || isActive(summary.last_run)));
}

/** 403 (turned off, no access) and 404 (no analysis yet) will not change on a retry. */
function retryServerErrors(failureCount: number, error: Error): boolean {
  if (error instanceof ApiError && error.status >= 400 && error.status < 500) return false;
  return failureCount < 1;
}

export function isForbidden(error: unknown): boolean {
  return error instanceof ApiError && error.status === 403;
}

export function isNotFound(error: unknown): boolean {
  return error instanceof ApiError && error.status === 404;
}

function withBranch(branch: string) {
  return queryString({ branch_id: branch });
}

/** The query string for the rules list and its exports. */
export function rulesQuery(branch: string, filters: RuleFilters): string {
  return queryString({ branch_id: branch, ...filters });
}

export function rulesExportPath(
  branch: string,
  filters: RuleFilters,
  kind: "csv" | "xlsx",
): string {
  const { mode, product_id, category, min_lift, sort } = filters;
  return `${BASE}/rules/export.${kind}${queryString({
    branch_id: branch,
    mode,
    product_id,
    category,
    min_lift,
    sort,
  })}`;
}

/**
 * Overview numbers. While a run is queued or running it is checked every 2 seconds. When the
 * run ends, everything else under ["assortment"] is reloaded so every page shows the new results.
 */
export function useSummary(branch: string) {
  const queryClient = useQueryClient();
  const queryKey = assortmentKeys.summary(branch);
  return useQuery({
    queryKey,
    queryFn: async () => {
      const before = queryClient.getQueryData<Summary>(queryKey);
      const next = await api<Summary>(`${BASE}/summary${withBranch(branch)}`);
      if (runInProgress(before) && !runInProgress(next)) {
        void queryClient.invalidateQueries({
          queryKey: assortmentKeys.all,
          predicate: (query) => !(query.queryKey[1] === "summary" && query.queryKey[2] === branch),
        });
      }
      return next;
    },
    refetchInterval: (query) => (runInProgress(query.state.data) ? POLL_MS : false),
    retry: retryServerErrors,
  });
}

export function useBranches() {
  return useQuery({
    queryKey: assortmentKeys.branches,
    queryFn: () => api<AssortmentBranch[]>(`${BASE}/branches`),
    staleTime: 5 * 60 * 1000,
    retry: retryServerErrors,
  });
}

export function useRuns(branch: string) {
  return useQuery({
    queryKey: assortmentKeys.runs(branch),
    queryFn: () => api<Run[]>(`${BASE}/runs${withBranch(branch)}`),
    refetchInterval: (query) => (query.state.data?.some(isActive) ? POLL_MS : false),
    retry: retryServerErrors,
  });
}

export function useLatestRun(branch: string) {
  return useQuery({
    queryKey: assortmentKeys.latestRun(branch),
    queryFn: () => api<Run | null>(`${BASE}/runs/latest${withBranch(branch)}`),
    refetchInterval: (query) => (isActive(query.state.data) ? POLL_MS : false),
    retry: retryServerErrors,
  });
}

/** Start an analysis. The summary is reloaded right away, which starts the 2-second checks. */
export function useStartRun() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: RunInput) => api<Run>(`${BASE}/runs`, { method: "POST", json: input }),
    onSuccess: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: ["assortment", "summary"] }),
        queryClient.invalidateQueries({ queryKey: ["assortment", "runs"] }),
        queryClient.invalidateQueries({ queryKey: ["assortment", "latest-run"] }),
      ]),
  });
}

export function useRules(branch: string, filters: RuleFilters) {
  return useQuery({
    queryKey: assortmentKeys.rules(branch, filters),
    queryFn: () => api<RulePage>(`${BASE}/rules${rulesQuery(branch, filters)}`),
    placeholderData: keepPreviousData,
    retry: retryServerErrors,
  });
}

export function useProductSearch(search: string) {
  const text = search.trim();
  return useQuery({
    queryKey: assortmentKeys.products(text),
    queryFn: () => api<Product[]>(`${BASE}/products${queryString({ search: text })}`),
    enabled: text.length >= 2,
    staleTime: 60 * 1000,
    retry: retryServerErrors,
  });
}

export function useRecommendations(productId: string | null, branch: string) {
  return useQuery({
    queryKey: assortmentKeys.recommendations(productId ?? "", branch),
    queryFn: () =>
      api<Recommendations>(
        `${BASE}/recommendations${queryString({ product_id: productId, branch_id: branch })}`,
      ),
    enabled: productId !== null,
    retry: retryServerErrors,
  });
}

export function useBundles(branch: string) {
  return useQuery({
    queryKey: assortmentKeys.bundles(branch),
    queryFn: () => api<Bundle[]>(`${BASE}/bundles${withBranch(branch)}`),
    retry: retryServerErrors,
  });
}

export function useShelfSuggestions(branch: string) {
  return useQuery({
    queryKey: assortmentKeys.shelf(branch),
    queryFn: () => api<ShelfSuggestion[]>(`${BASE}/shelf-suggestions${withBranch(branch)}`),
    retry: retryServerErrors,
  });
}

export function useBranchComparison(pair: string) {
  return useQuery({
    queryKey: assortmentKeys.branchComparison(pair),
    queryFn: () => api<BranchComparison>(`${BASE}/branch-comparison${queryString({ pair })}`),
    placeholderData: keepPreviousData,
    retry: retryServerErrors,
  });
}

export function useSeasonal(branch: string) {
  return useQuery({
    queryKey: assortmentKeys.seasonal(branch),
    queryFn: () => api<Seasonal>(`${BASE}/seasonal${withBranch(branch)}`),
    retry: retryServerErrors,
  });
}
