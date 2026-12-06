import { useQuery, useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";

import { api, SESSION_EXPIRED_EVENT, tokens } from "@shared/index";

import type { LoginResponse, User } from "../types";

type AuthStatus = "loading" | "authenticated" | "anonymous";

interface AuthContextValue {
  status: AuthStatus;
  user: User | null;
  login: (email: string, password: string) => Promise<User>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export const ME_QUERY_KEY = ["auth", "me"];

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [hasToken, setHasToken] = useState(() => tokens.access() !== null);

  const me = useQuery({
    queryKey: ME_QUERY_KEY,
    queryFn: () => api<User>("/api/v1/auth/me"),
    enabled: hasToken,
    retry: false,
    staleTime: 5 * 60 * 1000,
  });

  const logout = useCallback(() => {
    tokens.clear();
    setHasToken(false);
    queryClient.clear();
  }, [queryClient]);

  useEffect(() => {
    window.addEventListener(SESSION_EXPIRED_EVENT, logout);
    return () => window.removeEventListener(SESSION_EXPIRED_EVENT, logout);
  }, [logout]);

  const login = useCallback(
    async (email: string, password: string) => {
      const result = await api<LoginResponse>("/api/v1/auth/login", {
        method: "POST",
        json: { email, password },
        auth: false,
      });
      tokens.save(result);
      queryClient.setQueryData(ME_QUERY_KEY, result.user);
      setHasToken(true);
      return result.user;
    },
    [queryClient],
  );

  const value = useMemo<AuthContextValue>(() => {
    let status: AuthStatus = "anonymous";
    if (hasToken && me.isSuccess) status = "authenticated";
    else if (hasToken && me.isPending) status = "loading";
    return { status, user: status === "authenticated" ? me.data! : null, login, logout };
  }, [hasToken, me.isSuccess, me.isPending, me.data, login, logout]);

  return <AuthContext value={value}>{children}</AuthContext>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
