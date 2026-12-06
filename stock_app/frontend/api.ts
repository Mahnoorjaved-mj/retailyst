import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, ApiError, queryString } from "@shared/index";

import type {
  DeadStock,
  OrderSettings,
  OrderSettingsInput,
  Product,
  ProductForecast,
  ReorderFilters,
  ReorderPage,
  Run,
  StockBranch,
  StockOutAlert,
  Summary,
  Velocity,
} from "./types";

const BASE = "/api/v1/stock";
const POLL_MS = 3000;

export const stockKeys = {
  all: ["stock"] as const,
  summary: (branch: string) => ["stock", "summary", branch] as const,
  branches: ["stock", "branches"] as const,
  runs: ["stock", "runs"] as const,
  reorder: (branch: string, filters: ReorderFilters) =>
    ["stock", "reorder", branch, filters] as const,
  alerts: (branch: string) => ["stock", "alerts", branch] as const,
  deadStock: (branch: string) => ["stock", "dead-stock", branch] as const,
  velocity: (branch: string) => ["stock", "velocity", branch] as const,
  products: (search: string) => ["stock", "products", search] as const,
  forecast: (productId: string, branch: string, days: number) =>
    ["stock", "forecast", productId, branch, days] as const,
  settings: ["stock", "settings"] as const,
};

/** True while a run waits or works. */
export function isActive(run: Run | null | undefined): boolean {
  return run?.status === "queued" || run?.status === "running";
}

function runInProgress(summary: Summary | undefined): boolean {
  return Boolean(summary && (isActive(summary.running) || isActive(summary.last_run)));
}

/** 403 (turned off, no access) and 404 (no forecast yet) will not change on a retry. */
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

export function reorderQuery(branch: string, filters: ReorderFilters): string {
  return queryString({
    branch_id: branch,
    category: filters.category,
    search: filters.search,
    show_all: filters.show_all ? "true" : undefined,
    page: filters.page,
    page_size: filters.page_size,
  });
}

export function reorderExportPath(
  branch: string,
  filters: ReorderFilters,
  kind: "csv" | "xlsx",
): string {
  return `${BASE}/reorder-list/export.${kind}${queryString({
    branch_id: branch,
    category: filters.category,
    search: filters.search,
    show_all: filters.show_all ? "true" : undefined,
  })}`;
}

/**
 * Overview numbers. While a run is queued or running it is checked every 3 seconds. When the
 * run ends, everything else under ["stock"] is reloaded so every page shows the new results.
 */
export function useSummary(branch: string) {
  const queryClient = useQueryClient();
  const queryKey = stockKeys.summary(branch);
  return useQuery({
    queryKey,
    queryFn: async () => {
      const before = queryClient.getQueryData<Summary>(queryKey);
      const next = await api<Summary>(`${BASE}/summary${withBranch(branch)}`);
      if (runInProgress(before) && !runInProgress(next)) {
        void queryClient.invalidateQueries({
          queryKey: stockKeys.all,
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
    queryKey: stockKeys.branches,
    queryFn: () => api<StockBranch[]>(`${BASE}/branches`),
    staleTime: 5 * 60 * 1000,
    retry: retryServerErrors,
  });
}

export function useRuns() {
  return useQuery({
    queryKey: stockKeys.runs,
    queryFn: () => api<Run[]>(`${BASE}/runs`),
    refetchInterval: (query) => (query.state.data?.some(isActive) ? POLL_MS : false),
    retry: retryServerErrors,
  });
}

/** Start a forecast. The summary is reloaded right away, which starts the checks. */
export function useStartRun() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => api<Run>(`${BASE}/runs`, { method: "POST" }),
    onSuccess: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: ["stock", "summary"] }),
        queryClient.invalidateQueries({ queryKey: stockKeys.runs }),
      ]),
  });
}

export function useReorderList(branch: string, filters: ReorderFilters) {
  return useQuery({
    queryKey: stockKeys.reorder(branch, filters),
    queryFn: () => api<ReorderPage>(`${BASE}/reorder-list${reorderQuery(branch, filters)}`),
    placeholderData: keepPreviousData,
    retry: retryServerErrors,
  });
}

export function useAlerts(branch: string) {
  return useQuery({
    queryKey: stockKeys.alerts(branch),
    queryFn: () => api<StockOutAlert[]>(`${BASE}/alerts${withBranch(branch)}`),
    retry: retryServerErrors,
  });
}

export function useDeadStock(branch: string) {
  return useQuery({
    queryKey: stockKeys.deadStock(branch),
    queryFn: () => api<DeadStock>(`${BASE}/dead-stock${withBranch(branch)}`),
    retry: retryServerErrors,
  });
}

export function useVelocity(branch: string) {
  return useQuery({
    queryKey: stockKeys.velocity(branch),
    queryFn: () => api<Velocity>(`${BASE}/velocity${withBranch(branch)}`),
    retry: retryServerErrors,
  });
}

export function useProductSearch(search: string) {
  const text = search.trim();
  return useQuery({
    queryKey: stockKeys.products(text),
    queryFn: () => api<Product[]>(`${BASE}/products${queryString({ search: text })}`),
    enabled: text.length >= 2,
    staleTime: 60 * 1000,
    retry: retryServerErrors,
  });
}

export function useForecast(productId: string | null, branch: string, days: number) {
  return useQuery({
    queryKey: stockKeys.forecast(productId ?? "", branch, days),
    queryFn: () =>
      api<ProductForecast>(
        `${BASE}/forecast${queryString({ product_id: productId, branch_id: branch, days })}`,
      ),
    enabled: productId !== null,
    placeholderData: keepPreviousData,
    retry: retryServerErrors,
  });
}

export function useOrderSettings() {
  return useQuery({
    queryKey: stockKeys.settings,
    queryFn: () => api<OrderSettings>(`${BASE}/order-settings`),
    retry: retryServerErrors,
  });
}

export function useSaveOrderSettings() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: OrderSettingsInput) =>
      api<OrderSettings>(`${BASE}/order-settings`, { method: "PUT", json: input }),
    onSuccess: (data) => queryClient.setQueryData(stockKeys.settings, data),
  });
}
