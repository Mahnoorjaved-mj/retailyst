import { screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { mockFetch } from "@shared/test/mockFetch";

import { logIn, renderAt, STORE_ADMIN } from "../test/renderApp";

const STAFF = {
  ...STORE_ADMIN,
  role: "staff",
  apps: ["stock"],
  permissions: { can_upload: false, can_use_whatsapp: false, can_approve: false },
};

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("app and role guards", () => {
  it("shows a no-access card for an app the user cannot open", async () => {
    logIn();
    mockFetch({ "GET /api/v1/auth/me": STAFF });

    renderAt("/pricing");

    expect(
      await screen.findByRole("heading", { name: "You do not have access to this page" }),
    ).toBeInTheDocument();
  });

  it("lists only the user's apps and sections in the sidebar", async () => {
    logIn();
    mockFetch({ "GET /api/v1/auth/me": STAFF });

    renderAt("/");

    const nav = await screen.findByRole("navigation", { name: "Main" });
    expect(within(nav).getByRole("link", { name: /Stock/ })).toBeInTheDocument();
    expect(within(nav).queryByRole("link", { name: /Pricing/ })).not.toBeInTheDocument();
    expect(within(nav).queryByRole("link", { name: /Upload data/ })).not.toBeInTheDocument();
    expect(within(nav).getByRole("link", { name: /Upload history/ })).toBeInTheDocument();
    expect(within(nav).queryByRole("link", { name: /Users/ })).not.toBeInTheDocument();
  });

  it("keeps staff out of the settings pages", async () => {
    logIn();
    mockFetch({ "GET /api/v1/auth/me": STAFF });

    renderAt("/settings/users");

    expect(
      await screen.findByRole("heading", { name: "You do not have access to this page" }),
    ).toBeInTheDocument();
  });
});
