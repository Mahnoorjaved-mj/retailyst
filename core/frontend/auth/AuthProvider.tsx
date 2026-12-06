import { useQuery, useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";

import { api, SESSION_EXPIRED_EVENT, tokens } from "@shared/index";

import type { LoginResponse, Me } from "../types";

type AuthStatus = "loading" | "authenticated" | "anonymous";

interface AuthContextValue {
  status: AuthStatus;
  user: Me | null;
  login: (email: string, password: string) => Promise<Me>;
  /** Save the tokens of a login-style reply (for example after accepting an invite). */
  loginWithTokens: (result: LoginResponse) => Promise<Me>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export const ME_QUERY_KEY = ["auth", "me"];

const fetchMe = () => api<Me>("/api/v1/auth/me");

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [hasToken, setHasToken] = useState(() => tokens.access() !== null);

  const me = useQuery({
    queryKey: ME_QUERY_KEY,
    queryFn: fetchMe,
    enabled: hasToken,
    retry: false,
    staleTime: 5 * 60 * 1000,
  });

  const logout = useCallback(() => {
    // Revoke this login on the server too (ADR 0018). Errors are ignored: the tokens are
    // removed from this browser either way. After an expired session there is no token.
    const refreshToken = tokens.refresh();
    if (refreshToken) {
      api("/api/v1/auth/logout", {
        method: "POST",
        json: { refresh_token: refreshToken },
        auth: false,
        keepalive: true,
      }).catch(() => undefined);
    }
    tokens.clear();
    setHasToken(false);
    queryClient.clear();
  }, [queryClient]);

  useEffect(() => {
    window.addEventListener(SESSION_EXPIRED_EVENT, logout);
    return () => window.removeEventListener(SESSION_EXPIRED_EVENT, logout);
  }, [logout]);

  const loginWithTokens = useCallback(
    async (result: LoginResponse) => {
      tokens.save(result);
      try {
        const user = await queryClient.fetchQuery({ queryKey: ME_QUERY_KEY, queryFn: fetchMe });
        setHasToken(true);
        return user;
      } catch (err) {
        tokens.clear();
        throw err;
      }
    },
    [queryClient],
  );

  const login = useCallback(
    async (email: string, password: string) => {
      const result = await api<LoginResponse>("/api/v1/auth/login", {
        method: "POST",
        json: { email, password },
        auth: false,
      });
      return loginWithTokens(result);
    },
    [loginWithTokens],
  );

  const value = useMemo<AuthContextValue>(() => {
    let status: AuthStatus = "anonymous";
    if (hasToken && me.isSuccess) status = "authenticated";
    else if (hasToken && me.isPending) status = "loading";
    return {
      status,
      user: status === "authenticated" ? me.data! : null,
      login,
      loginWithTokens,
      logout,
    };
  }, [hasToken, me.isSuccess, me.isPending, me.data, login, loginWithTokens, logout]);

  return <AuthContext value={value}>{children}</AuthContext>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}

/** The logged-in user. Only use it on pages behind <RequireAuth>. */
export function useMe(): Me {
  const { user } = useAuth();
  if (!user) throw new Error("useMe needs a logged-in user");
  return user;
}
