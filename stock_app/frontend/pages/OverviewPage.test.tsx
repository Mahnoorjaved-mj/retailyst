import { screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { logIn, renderAt, STORE_ADMIN } from "@core/test/renderApp";
import { mockFetch } from "@shared/test/mockFetch";

import { BRANCHES, DONE_RUN, SUMMARY } from "../test/fixtures";

// The first wait is longer: the app loads each page on demand, which is slow on a cold start.
const FIRST_LOAD = { timeout: 5000 };

afterEach(() => {
  vi.unstubAllGlobals();
});

function card(label: string) {
  return screen.getByText(label).parentElement as HTMLElement;
}

describe("Stock overview", () => {
  it("shows the four cards, the last run and the run button", async () => {
    logIn();
    mockFetch({
      "GET /api/v1/auth/me": STORE_ADMIN,
      "GET /api/v1/stock/summary": { ...SUMMARY, stale: true },
      "GET /api/v1/stock/branches": BRANCHES,
      "GET /api/v1/stock/runs": [DONE_RUN],
    });

    renderAt("/stock");

    expect(await screen.findByText("Items to reorder", {}, FIRST_LOAD)).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Stock", level: 1 })).toBeInTheDocument();
    expect(within(card("Items to reorder")).getByText("37")).toBeInTheDocument();
    expect(within(card("Running out soon")).getByText("12")).toBeInTheDocument();
    expect(within(card("Dead stock value")).getByText("PKR 48,250")).toBeInTheDocument();
    expect(within(card("Forecast accuracy")).getByText("58%")).toBeInTheDocument();
    expect(screen.getByText(/New sales since the last forecast/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Run forecast now" })).toBeEnabled();
    expect(await screen.findByRole("table", { name: "Recent runs" })).toBeInTheDocument();

    const tabs = screen.getByRole("navigation", { name: "Stock" });
    expect(within(tabs).getByRole("link", { name: "Reorder list" })).toBeInTheDocument();
    expect(within(tabs).getByRole("link", { name: "Order settings" })).toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "Branch" })).toHaveValue("");
  });

  it("asks for sales and stock first when the store has none", async () => {
    logIn();
    mockFetch({
      "GET /api/v1/auth/me": STORE_ADMIN,
      "GET /api/v1/stock/summary": {
        ...SUMMARY,
        data_up_to: null,
        has_stock: false,
        last_run: null,
        latest_done: null,
      },
      "GET /api/v1/stock/branches": BRANCHES,
    });

    renderAt("/stock");

    expect(
      await screen.findByText("Upload sales and stock first", {}, FIRST_LOAD),
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Upload sales and stock" })).toHaveAttribute(
      "href",
      "/data/upload",
    );
  });

  it("explains when there is not enough data", async () => {
    logIn();
    mockFetch({
      "GET /api/v1/auth/me": STORE_ADMIN,
      "GET /api/v1/stock/summary": {
        ...SUMMARY,
        last_run: { ...DONE_RUN, status: "not_enough_data", metrics: {} },
        latest_done: null,
      },
      "GET /api/v1/stock/branches": BRANCHES,
      "GET /api/v1/stock/runs": [],
    });

    renderAt("/stock");

    expect(
      await screen.findByText(/at least 28 days of sales/, {}, FIRST_LOAD),
    ).toBeInTheDocument();
    expect(screen.queryByText("Items to reorder")).not.toBeInTheDocument();
  });
});
