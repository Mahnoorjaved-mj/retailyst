import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { logIn, renderAt, STORE_ADMIN } from "@core/test/renderApp";
import { jsonResponse, mockFetch } from "@shared/test/mockFetch";

import { BRANCHES, SUMMARY, TEA_MILK, TEA_SUGAR, rulePage } from "../test/fixtures";

// The first wait is longer: the app loads each page on demand, which is slow on a cold start.
const FIRST_LOAD = { timeout: 5000 };

afterEach(() => {
  vi.unstubAllGlobals();
});

/** The rules URLs the page asked for, in order. */
function rulesCalls(spy: ReturnType<typeof mockFetch>): URL[] {
  return spy.mock.calls
    .map(([input]) => new URL(String(input), "http://localhost"))
    .filter((url) => url.pathname === "/api/v1/assortment/rules");
}

function mockApi(rules: unknown = rulePage([TEA_SUGAR, TEA_MILK])) {
  logIn();
  return mockFetch({
    "GET /api/v1/auth/me": STORE_ADMIN,
    "GET /api/v1/assortment/summary": SUMMARY,
    "GET /api/v1/assortment/branches": BRANCHES,
    "GET /api/v1/assortment/rules": rules,
  });
}

describe("Bought together", () => {
  it("lists each pair with its plain-language meaning", async () => {
    mockApi();

    renderAt("/assortment/bought-together");

    const table = await screen.findByRole(
      "table",
      { name: "Products bought together" },
      FIRST_LOAD,
    );
    expect(within(table).getByText("62% of bills with Tea also have Sugar.")).toBeInTheDocument();
    expect(within(table).getByText("48% of bills with Tea also have Milk.")).toBeInTheDocument();
    expect(screen.getByText("2 pairs found")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Export CSV" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Export Excel" })).toBeInTheDocument();
  });

  it("asks for the picked mode", async () => {
    const spy = mockApi();

    renderAt("/assortment/bought-together");
    await screen.findByRole("table", { name: "Products bought together" }, FIRST_LOAD);
    expect(rulesCalls(spy).at(-1)?.searchParams.get("mode")).toBe("medium");

    await userEvent.click(screen.getByRole("button", { name: "Strong" }));

    expect(screen.getByRole("button", { name: "Strong" })).toHaveAttribute("aria-pressed", "true");
    await waitFor(() => expect(rulesCalls(spy).at(-1)?.searchParams.get("mode")).toBe("strong"));
    expect(screen.getByText(/In at least 2% of bills, 50% confidence/)).toBeInTheDocument();
  });

  it("shows support, confidence and lift columns in expert view", async () => {
    mockApi();

    renderAt("/assortment/bought-together");
    const table = await screen.findByRole(
      "table",
      { name: "Products bought together" },
      FIRST_LOAD,
    );
    expect(within(table).queryByRole("columnheader", { name: "Lift" })).not.toBeInTheDocument();

    await userEvent.click(screen.getByRole("switch", { name: "Expert" }));

    expect(within(table).getByRole("columnheader", { name: "Support %" })).toBeInTheDocument();
    expect(within(table).getByRole("columnheader", { name: "Confidence %" })).toBeInTheDocument();
    expect(within(table).getByRole("columnheader", { name: "Lift" })).toBeInTheDocument();
    expect(within(table).getByText("3.1%")).toBeInTheDocument();
    expect(within(table).getByText("62%")).toBeInTheDocument();
    expect(within(table).getByText("2.40")).toBeInTheDocument();
    expect(screen.getByLabelText("Min support %")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Run with these values" })).toBeInTheDocument();
  });

  it("hides the tab when the feature is turned off", async () => {
    mockApi(() => jsonResponse({ detail: "This feature is turned off." }, 403));

    renderAt("/assortment/bought-together");

    expect(
      await screen.findByText("This feature is turned off for your store", {}, FIRST_LOAD),
    ).toBeInTheDocument();
    const tabs = screen.getByRole("navigation", { name: "Assortment" });
    await waitFor(() =>
      expect(within(tabs).queryByRole("link", { name: "Bought together" })).not.toBeInTheDocument(),
    );
    expect(within(tabs).getByRole("link", { name: "Overview" })).toBeInTheDocument();
  });
});
