import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { logIn, renderAt, STORE_ADMIN } from "@core/test/renderApp";
import { jsonResponse, mockFetch } from "@shared/test/mockFetch";

import { BRANCHES, DONE_RUN, SUMMARY } from "../test/fixtures";

// The first wait is longer: the app loads each page on demand, which is slow on a cold start.
const FIRST_LOAD = { timeout: 5000 };

afterEach(() => {
  vi.unstubAllGlobals();
});

function card(label: string) {
  return screen.getByText(label).parentElement as HTMLElement;
}

describe("Assortment overview", () => {
  it("shows the summary cards, the top pairs and the recent runs", async () => {
    logIn();
    mockFetch({
      "GET /api/v1/auth/me": STORE_ADMIN,
      "GET /api/v1/assortment/summary": { ...SUMMARY, stale: true },
      "GET /api/v1/assortment/branches": BRANCHES,
      "GET /api/v1/assortment/runs": [DONE_RUN],
    });

    renderAt("/assortment");

    expect(
      await screen.findByText("62% of bills with Tea also have Sugar.", {}, FIRST_LOAD),
    ).toBeInTheDocument();
    expect(screen.getByText("48% of bills with Tea also have Milk.")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Assortment", level: 1 })).toBeInTheDocument();
    expect(within(card("Bills analysed")).getByText("1,240")).toBeInTheDocument();
    expect(within(card("Strong pairs found")).getByText("12")).toBeInTheDocument();
    expect(within(card("Last run")).getByText("Done")).toBeInTheDocument();
    expect(card("Data up to")).toHaveTextContent("2026");
    expect(screen.getByText(/New sales since the last run/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Run analysis now" })).toBeEnabled();
    expect(await screen.findByRole("table", { name: "Recent runs" })).toBeInTheDocument();

    const tabs = screen.getByRole("navigation", { name: "Assortment" });
    expect(within(tabs).getByRole("link", { name: "Bought together" })).toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "Branch" })).toHaveValue("");
  });

  it("asks for sales first when the store has none", async () => {
    logIn();
    mockFetch({
      "GET /api/v1/auth/me": STORE_ADMIN,
      "GET /api/v1/assortment/summary": {
        ...SUMMARY,
        data_up_to: null,
        last_run: null,
        latest_done: null,
        strong_pairs: 0,
        top_pairs: [],
      },
      "GET /api/v1/assortment/branches": BRANCHES,
    });

    renderAt("/assortment");

    expect(await screen.findByText("Upload sales first", {}, FIRST_LOAD)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Upload sales" })).toHaveAttribute(
      "href",
      "/data/upload",
    );
  });

  it("shows the message when a run is already going", async () => {
    logIn();
    mockFetch({
      "GET /api/v1/auth/me": STORE_ADMIN,
      "GET /api/v1/assortment/summary": SUMMARY,
      "GET /api/v1/assortment/branches": BRANCHES,
      "GET /api/v1/assortment/runs": [DONE_RUN],
      "POST /api/v1/assortment/runs": () =>
        jsonResponse({ detail: "An analysis is already running for your store." }, 409),
    });

    renderAt("/assortment");
    await userEvent.click(
      await screen.findByRole("button", { name: "Run analysis now" }, FIRST_LOAD),
    );

    expect(
      await screen.findByText("An analysis is already running for your store."),
    ).toBeInTheDocument();
  });
});
