import { useQuery } from "@tanstack/react-query";

import { api, queryString } from "@shared/index";

export interface SalesNumbers {
  sales: number;
  bills: number;
  average_bill: number;
}

export interface HomeAction {
  app: "assortment" | "stock" | "pricing";
  kind: string;
  title: string;
  detail: string;
  count: number;
  link: string;
}

export interface HomeData {
  store_name: string;
  currency: string;
  branch_id: string | null;
  today: SalesNumbers;
  this_week: SalesNumbers;
  last_week: SalesNumbers;
  week_change_pct: number | null;
  data_up_to: string | null;
  actions: HomeAction[];
}

export interface BranchOption {
  id: string;
  code: string;
  name: string;
}

export function useHome(branchId: string | null, enabled: boolean) {
  return useQuery({
    queryKey: ["home", branchId ?? "all"],
    queryFn: () =>
      api<HomeData>(`/api/v1/home${queryString({ branch_id: branchId ?? undefined })}`),
    enabled,
  });
}

export function useMyBranches(enabled: boolean) {
  return useQuery({
    queryKey: ["store", "branches"],
    queryFn: () => api<BranchOption[]>("/api/v1/store/branches"),
    enabled,
  });
}
