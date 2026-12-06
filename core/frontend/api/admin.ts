import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, queryString } from "@shared/index";

import type {
  AppSwitch,
  AuditLogEntry,
  AuditLogFilters,
  Store,
  StoreDetail,
  StoreSettings,
  StoreStatus,
  StoreUser,
} from "../types";

const BASE = "/api/v1/admin";

export const adminKeys = {
  all: ["admin"] as const,
  stores: (filters: { search?: string; status?: StoreStatus | "" }) =>
    ["admin", "stores", filters] as const,
  store: (id: string) => ["admin", "store", id] as const,
  users: (id: string) => ["admin", "store", id, "users"] as const,
  apps: (id: string) => ["admin", "store", id, "apps"] as const,
  audit: (filters: AuditLogFilters) => ["admin", "audit", filters] as const,
};

export function useStores(filters: { search?: string; status?: StoreStatus | "" } = {}) {
  return useQuery({
    queryKey: adminKeys.stores(filters),
    queryFn: () => api<Store[]>(`${BASE}/stores${queryString(filters)}`),
  });
}

export function useStore(id: string) {
  return useQuery({
    queryKey: adminKeys.store(id),
    queryFn: () => api<StoreDetail>(`${BASE}/stores/${id}`),
  });
}

export function useCreateStore() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: StoreSettings) =>
      api<StoreDetail>(`${BASE}/stores`, { method: "POST", json: body }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: adminKeys.all }),
  });
}

export function useUpdateStore(id: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: Partial<StoreSettings>) =>
      api<StoreDetail>(`${BASE}/stores/${id}`, { method: "PATCH", json: body }),
    onSuccess: (store) => {
      queryClient.setQueryData(adminKeys.store(id), store);
      return queryClient.invalidateQueries({ queryKey: adminKeys.all });
    },
  });
}

/** Suspend or reactivate a store. */
export function useSetStoreStatus(id: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (action: "suspend" | "reactivate") =>
      api<StoreDetail>(`${BASE}/stores/${id}/${action}`, { method: "POST" }),
    onSuccess: (store) => {
      queryClient.setQueryData(adminKeys.store(id), store);
      return queryClient.invalidateQueries({ queryKey: adminKeys.all });
    },
  });
}

export function useStoreUsers(id: string) {
  return useQuery({
    queryKey: adminKeys.users(id),
    queryFn: () => api<StoreUser[]>(`${BASE}/stores/${id}/users`),
  });
}

export function useInviteStoreAdmin(id: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: { email: string; full_name: string }) =>
      api<StoreUser>(`${BASE}/stores/${id}/store-admin`, { method: "POST", json: body }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: adminKeys.store(id) }),
  });
}

export function useStoreApps(id: string) {
  return useQuery({
    queryKey: adminKeys.apps(id),
    queryFn: () => api<AppSwitch[]>(`${BASE}/stores/${id}/apps`),
  });
}

/** Turn an app or a feature on or off. The reply is the full list of switches. */
export function useSetSwitch(id: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      type,
      key,
      enabled,
    }: {
      type: "app" | "feature";
      key: string;
      enabled: boolean;
    }) =>
      api<AppSwitch[]>(`${BASE}/stores/${id}/${type === "app" ? "apps" : "features"}/${key}`, {
        method: "PUT",
        json: { enabled },
      }),
    onSuccess: (switches) => {
      queryClient.setQueryData(adminKeys.apps(id), switches);
      return queryClient.invalidateQueries({ queryKey: ["admin", "audit"] });
    },
  });
}

export function useAuditLog(filters: AuditLogFilters) {
  return useQuery({
    queryKey: adminKeys.audit(filters),
    queryFn: () =>
      api<AuditLogEntry[]>(
        `${BASE}/audit-log${queryString({ ...filters } as Record<string, string | number | undefined>)}`,
      ),
  });
}
