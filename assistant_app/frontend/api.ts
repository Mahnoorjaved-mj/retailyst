import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, ApiError, queryString } from "@shared/index";

import type { AskInput, AskReply, History, Usage } from "./types";

const BASE = "/api/v1/assistant";

export const assistantKeys = {
  all: ["assistant"] as const,
  history: ["assistant", "history"] as const,
  suggestions: ["assistant", "suggestions"] as const,
  usage: ["assistant", "usage"] as const,
};

/** 403 (turned off, no access) will not change on a retry. */
function retryServerErrors(failureCount: number, error: Error): boolean {
  if (error instanceof ApiError && error.status >= 400 && error.status < 500) return false;
  return failureCount < 1;
}

export function isForbidden(error: unknown): boolean {
  return error instanceof ApiError && error.status === 403;
}

export function isLimitReached(error: unknown): boolean {
  return error instanceof ApiError && error.status === 429;
}

export function isUnavailable(error: unknown): boolean {
  return error instanceof ApiError && error.status === 503;
}

/** The user's latest chat, so it is still there after a page reload. */
export function useLatestChat() {
  return useQuery({
    queryKey: assistantKeys.history,
    queryFn: () => api<History>(`${BASE}/history${queryString({})}`),
    staleTime: Infinity,
    retry: retryServerErrors,
  });
}

export function useSuggestedQuestions() {
  return useQuery({
    queryKey: assistantKeys.suggestions,
    queryFn: () => api<string[]>(`${BASE}/suggested-questions`),
    staleTime: 5 * 60 * 1000,
    retry: retryServerErrors,
  });
}

export function useUsage() {
  return useQuery({
    queryKey: assistantKeys.usage,
    queryFn: () => api<Usage>(`${BASE}/usage`),
    retry: retryServerErrors,
  });
}

export function useAsk() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: AskInput) => api<AskReply>(`${BASE}/ask`, { method: "POST", json: input }),
    onSettled: () => queryClient.invalidateQueries({ queryKey: assistantKeys.usage }),
  });
}
