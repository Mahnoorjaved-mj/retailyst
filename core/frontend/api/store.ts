import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@shared/index";

import { ME_QUERY_KEY } from "../auth/AuthProvider";
import type {
  Branch,
  MessageResponse,
  Role,
  Store,
  StoreSettings,
  StoreUser,
  UserAccess,
  UserAccessInput,
  WebhookEvent,
  WebhookKeyCreated,
  WebhookStatus,
  WebhookTestResult,
} from "../types";

const BASE = "/api/v1/store";

export const storeKeys = {
  all: ["store"] as const,
  store: ["store", "settings"] as const,
  branches: ["store", "branches"] as const,
  users: ["store", "users"] as const,
  access: (userId: string) => ["store", "users", userId, "access"] as const,
  webhook: ["store", "webhook"] as const,
};

export function useMyStore() {
  return useQuery({ queryKey: storeKeys.store, queryFn: () => api<Store>(BASE) });
}

export function useUpdateMyStore() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: Partial<StoreSettings>) => api<Store>(BASE, { method: "PATCH", json: body }),
    onSuccess: (store) => {
      queryClient.setQueryData(storeKeys.store, store);
      // The store name is shown in the top bar.
      return queryClient.invalidateQueries({ queryKey: ME_QUERY_KEY });
    },
  });
}

export function useBranches() {
  return useQuery({
    queryKey: storeKeys.branches,
    queryFn: () => api<Branch[]>(`${BASE}/branches`),
  });
}

/** Add a branch (no id) or change one (with id). */
export function useSaveBranch() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, ...body }: { id?: string; code: string; name: string }) =>
      id
        ? api<Branch>(`${BASE}/branches/${id}`, { method: "PATCH", json: body })
        : api<Branch>(`${BASE}/branches`, { method: "POST", json: body }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: storeKeys.branches }),
  });
}

export function useStoreUsersList() {
  return useQuery({
    queryKey: storeKeys.users,
    queryFn: () => api<StoreUser[]>(`${BASE}/users`),
  });
}

export function useInviteUser() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: { email: string; full_name: string; role: Role }) =>
      api<StoreUser>(`${BASE}/users`, { method: "POST", json: body }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: storeKeys.users }),
  });
}

export function useDeactivateUser() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (userId: string) =>
      api<StoreUser>(`${BASE}/users/${userId}/deactivate`, { method: "POST" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: storeKeys.users }),
  });
}

export function useResendInvite() {
  return useMutation({
    mutationFn: (userId: string) =>
      api<MessageResponse>(`${BASE}/users/${userId}/resend-invite`, { method: "POST" }),
  });
}

export function useUserAccess(userId: string) {
  return useQuery({
    queryKey: storeKeys.access(userId),
    queryFn: () => api<UserAccess>(`${BASE}/users/${userId}/access`),
  });
}

export function useSaveUserAccess(userId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: UserAccessInput) =>
      api<UserAccess>(`${BASE}/users/${userId}/access`, { method: "PUT", json: body }),
    onSuccess: (access) => {
      queryClient.setQueryData(storeKeys.access(userId), access);
      return queryClient.invalidateQueries({ queryKey: ME_QUERY_KEY });
    },
  });
}

export function useWebhookStatus() {
  return useQuery({
    queryKey: storeKeys.webhook,
    queryFn: () => api<WebhookStatus>(`${BASE}/webhook`),
    refetchInterval: 30_000,
  });
}

export function useRotateWebhookKey() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => api<WebhookKeyCreated>(`${BASE}/webhook/rotate`, { method: "POST" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: storeKeys.webhook }),
  });
}

export function useSendTestSale() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => api<WebhookTestResult>(`${BASE}/webhook/test`, { method: "POST" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: storeKeys.webhook }),
  });
}

export function useRetryWebhookEvent() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) =>
      api<WebhookEvent>(`${BASE}/webhook/events/${id}/retry`, { method: "POST" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: storeKeys.webhook }),
  });
}
