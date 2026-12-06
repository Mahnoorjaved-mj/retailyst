import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { createMemoryRouter, RouterProvider } from "react-router";

import { tokens } from "@shared/index";

import { AuthProvider } from "../auth/AuthProvider";
import { routes } from "../routes";
import type { Me } from "../types";

/** A Store Admin with every app and permission. */
export const STORE_ADMIN: Me = {
  id: "user-1",
  email: "sara@example.com",
  full_name: "Sara Khan",
  role: "store_admin",
  store_id: "store-1",
  is_active: true,
  store_name: "Demo Mart",
  apps: ["assortment", "stock", "pricing", "assistant"],
  permissions: { can_upload: true, can_use_whatsapp: true, can_approve: true },
};

/** Pretend a user is logged in (tokens in storage). Mock /auth/me with fetch as well. */
export function logIn() {
  tokens.save({ access_token: "test-access", refresh_token: "test-refresh" });
}

/** Render the whole app (router, query client, auth) at a path. */
export function renderAt(path: string) {
  const router = createMemoryRouter(routes, { initialEntries: [path] });
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <RouterProvider router={router} />
      </AuthProvider>
    </QueryClientProvider>,
  );
  return router;
}
