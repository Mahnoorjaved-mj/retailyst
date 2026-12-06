import { screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { logIn, renderAt, STORE_ADMIN } from "@core/test/renderApp";
import { jsonResponse, mockFetch } from "@shared/test/mockFetch";

import { BRANCHES, BREAD_ITEM, MILK_ITEM, SUMMARY, reorderPage } from "../test/fixtures";

const FIRST_LOAD = { timeout: 5000 };

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("Stock reorder list", () => {
  it("shows each item with stock, cover, quantity and the reason", async () => {
    logIn();
    mockFetch({
      "GET /api/v1/auth/me": STORE_ADMIN,
      "GET /api/v1/stock/summary": SUMMARY,
      "GET /api/v1/stock/branches": BRANCHES,
      "GET /api/v1/stock/reorder-list": reorderPage([BREAD_ITEM, MILK_ITEM]),
    });

    renderAt("/stock/reorder");

    const table = await screen.findByRole("table", { name: "Reorder list" }, FIRST_LOAD);
    const rows = within(table).getAllByRole("row");
    expect(rows).toHaveLength(3); // header + 2 items
    const milk = within(table).getByText("Milk 1L").closest("tr") as HTMLElement;
    expect(within(milk).getByText("Karachi")).toBeInTheDocument();
    expect(within(milk).getByText("180")).toBeInTheDocument();
    expect(within(milk).getByText("2 days")).toBeInTheDocument();
    expect(
      within(milk).getByText("2 days of stock left, delivery takes 3 days"),
    ).toBeInTheDocument();
    expect(within(table).getByText("Out of stock, delivery takes 3 days")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Export Excel" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Export CSV" })).toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "Category" })).toBeInTheDocument();
  });

  it("hides the tab and explains when the feature is off", async () => {
    logIn();
    mockFetch({
      "GET /api/v1/auth/me": STORE_ADMIN,
      "GET /api/v1/stock/summary": SUMMARY,
      "GET /api/v1/stock/branches": BRANCHES,
      "GET /api/v1/stock/reorder-list": () =>
        jsonResponse({ detail: "The feature 'Reorder list' is turned off." }, 403),
    });

    renderAt("/stock/reorder");

    expect(
      await screen.findByText("This feature is turned off for your store", {}, FIRST_LOAD),
    ).toBeInTheDocument();
    const tabs = screen.getByRole("navigation", { name: "Stock" });
    expect(within(tabs).queryByRole("link", { name: "Reorder list" })).not.toBeInTheDocument();
  });
});
