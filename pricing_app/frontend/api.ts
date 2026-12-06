import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, ApiError, queryString } from "@shared/index";

import type {
  CategoryMargin,
  CostAlert,
  ElasticityList,
  MarginFilters,
  MarginPage,
  PriceRules,
  ProductElasticity,
  ProductOption,
  Run,
  RulesInput,
  Suggestion,
  SuggestionPage,
  SuggestionStatus,
  Summary,
} from "./types";

export const BASE = "/api/v1/pricing";
const POLL_MS = 2000;

export const pricingKeys = {
  all: ["pricing"] as const,
  summary: ["pricing", "summary"] as const,
  runs: ["pricing", "runs"] as const,
  margins: (filters: MarginFilters) => ["pricing", "margins", filters] as const,
  categories: ["pricing", "categories"] as const,
  alerts: (resolved: boolean) => ["pricing", "cost-alerts", resolved] as const,
  suggestions: (status: SuggestionStatus, page: number) =>
    ["pricing", "suggestions", status, page] as const,
  elasticity: ["pricing", "elasticity"] as const,
  productElasticity: (productId: string) => ["pricing", "elasticity", productId] as const,
  rules: ["pricing", "rules"] as const,
  products: (search: string) => ["pricing", "products", search] as const,
};

/** True while a run waits or works. */
export function isActive(run: Run | null | undefined): boolean {
  return run?.status === "queued" || run?.status === "running";
}

function runInProgress(summary: Summary | undefined): boolean {
  return Boolean(summary && (isActive(summary.running) || isActive(summary.last_run)));
}

/** 403 (turned off, no access) and 404 (no run yet) will not change on a retry. */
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

/**
 * Overview numbers. While a run is queued or running it is checked every 2 seconds. When the
 * run ends, everything else under ["pricing"] is reloaded so every page shows the new results.
 */
export function useSummary() {
  const queryClient = useQueryClient();
  return useQuery({
    queryKey: pricingKeys.summary,
    queryFn: async () => {
      const before = queryClient.getQueryData<Summary>(pricingKeys.summary);
      const next = await api<Summary>(`${BASE}/summary`);
      if (runInProgress(before) && !runInProgress(next)) {
        void queryClient.invalidateQueries({
          queryKey: pricingKeys.all,
          predicate: (query) => query.queryKey[1] !== "summary",
        });
      }
      return next;
    },
    refetchInterval: (query) => (runInProgress(query.state.data) ? POLL_MS : false),
    retry: retryServerErrors,
  });
}

export function useRuns() {
  return useQuery({
    queryKey: pricingKeys.runs,
    queryFn: () => api<Run[]>(`${BASE}/runs`),
    refetchInterval: (query) => (query.state.data?.some(isActive) ? POLL_MS : false),
    retry: retryServerErrors,
  });
}

/** Start a run. The summary is reloaded right away, which starts the 2-second checks. */
export function useStartRun() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => api<Run>(`${BASE}/runs`, { method: "POST" }),
    onSuccess: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: pricingKeys.summary }),
        queryClient.invalidateQueries({ queryKey: pricingKeys.runs }),
      ]),
  });
}

export function useMargins(filters: MarginFilters) {
  return useQuery({
    queryKey: pricingKeys.margins(filters),
    queryFn: () =>
      api<MarginPage>(
        `${BASE}/margins${queryString({
          category: filters.category,
          search: filters.search.trim(),
          low_only: filters.low_only ? "true" : "",
          page: filters.page,
        })}`,
      ),
    placeholderData: keepPreviousData,
    retry: retryServerErrors,
  });
}

export function useCategoryMargins() {
  return useQuery({
    queryKey: pricingKeys.categories,
    queryFn: () => api<CategoryMargin[]>(`${BASE}/margins/categories`),
    retry: retryServerErrors,
  });
}

export function useCostAlerts(includeResolved: boolean) {
  return useQuery({
    queryKey: pricingKeys.alerts(includeResolved),
    queryFn: () =>
      api<CostAlert[]>(
        `${BASE}/cost-alerts${queryString({ include_resolved: includeResolved ? "true" : "" })}`,
      ),
    retry: retryServerErrors,
  });
}

export function useResolveAlert() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) =>
      api<CostAlert>(`${BASE}/cost-alerts/${id}/resolve`, { method: "POST" }),
    onSuccess: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: ["pricing", "cost-alerts"] }),
        queryClient.invalidateQueries({ queryKey: pricingKeys.summary }),
      ]),
  });
}

export function useSuggestions(status: SuggestionStatus, page: number) {
  return useQuery({
    queryKey: pricingKeys.suggestions(status, page),
    queryFn: () => api<SuggestionPage>(`${BASE}/suggestions${queryString({ status, page })}`),
    placeholderData: keepPreviousData,
    retry: retryServerErrors,
  });
}

function useReloadSuggestions() {
  const queryClient = useQueryClient();
  return () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: ["pricing", "suggestions"] }),
      queryClient.invalidateQueries({ queryKey: pricingKeys.summary }),
    ]);
}

export function useDecide() {
  const reload = useReloadSuggestions();
  return useMutation({
    mutationFn: ({ id, action }: { id: string; action: "accept" | "reject" }) =>
      api<Suggestion>(`${BASE}/suggestions/${id}/${action}`, { method: "POST" }),
    onSuccess: reload,
  });
}

export function useBulkDecide() {
  const reload = useReloadSuggestions();
  return useMutation({
    mutationFn: (input: { ids: string[]; action: "accept" | "reject" }) =>
      api<{ changed: number; skipped: number }>(`${BASE}/suggestions/bulk`, {
        method: "POST",
        json: input,
      }),
    onSuccess: reload,
  });
}

/** After an export the accepted prices become "exported": reload the lists. */
export function useAfterExport() {
  return useReloadSuggestions();
}

export function exportPath(kind: "csv" | "xlsx", includeExported: boolean): string {
  return `${BASE}/suggestions/export.${kind}${queryString({
    include_exported: includeExported ? "true" : "",
  })}`;
}

export function useElasticityList() {
  return useQuery({
    queryKey: pricingKeys.elasticity,
    queryFn: () => api<ElasticityList>(`${BASE}/elasticity`),
    retry: retryServerErrors,
  });
}

export function useProductElasticity(productId: string | null) {
  return useQuery({
    queryKey: pricingKeys.productElasticity(productId ?? ""),
    queryFn: () =>
      api<ProductElasticity>(`${BASE}/elasticity${queryString({ product_id: productId })}`),
    enabled: productId !== null,
    retry: retryServerErrors,
  });
}

export function useRules() {
  return useQuery({
    queryKey: pricingKeys.rules,
    queryFn: () => api<PriceRules>(`${BASE}/rules`),
    retry: retryServerErrors,
  });
}

export function useSaveRules() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: RulesInput) =>
      api<PriceRules>(`${BASE}/rules`, { method: "PUT", json: input }),
    onSuccess: (data) => {
      queryClient.setQueryData(pricingKeys.rules, data);
      return Promise.all([
        queryClient.invalidateQueries({ queryKey: pricingKeys.summary }),
        queryClient.invalidateQueries({ queryKey: ["pricing", "margins"] }),
        queryClient.invalidateQueries({ queryKey: pricingKeys.categories }),
      ]);
    },
  });
}

export function useProductSearch(search: string) {
  const text = search.trim();
  return useQuery({
    queryKey: pricingKeys.products(text),
    queryFn: () => api<ProductOption[]>(`${BASE}/products${queryString({ search: text })}`),
    enabled: text.length >= 2,
    staleTime: 60 * 1000,
    retry: retryServerErrors,
  });
}
