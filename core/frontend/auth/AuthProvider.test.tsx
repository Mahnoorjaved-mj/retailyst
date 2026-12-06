import { fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { tokens } from "@shared/index";
import { mockFetch } from "@shared/test/mockFetch";

import { logIn, renderAt, STORE_ADMIN } from "../test/renderApp";

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
});

describe("AuthProvider logout", () => {
  it("revokes the refresh token on the server and clears the tokens", async () => {
    logIn();
    const fetchSpy = mockFetch({
      "GET /api/v1/auth/me": STORE_ADMIN,
      "POST /api/v1/auth/logout": () => new Response(null, { status: 204 }),
    });

    renderAt("/");
    fireEvent.click(await screen.findByRole("button", { name: "Log out" }));

    expect(await screen.findByRole("heading", { name: "Log in" })).toBeInTheDocument();
    expect(tokens.refresh()).toBeNull();
    await waitFor(() =>
      expect(fetchSpy).toHaveBeenCalledWith(
        expect.stringContaining("/api/v1/auth/logout"),
        expect.objectContaining({
          method: "POST",
          body: JSON.stringify({ refresh_token: "test-refresh" }),
        }),
      ),
    );
  });
});
