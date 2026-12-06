import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { logIn, renderAt, STORE_ADMIN } from "@core/test/renderApp";
import { jsonResponse, mockFetch } from "@shared/test/mockFetch";

import { DONE_RUN, SUMMARY } from "../test/fixtures";

// The first wait is longer: the app loads each page on demand, which is slow on a cold start.
const FIRST_LOAD = { timeout: 5000 };

afterEach(() => {
  vi.unstubAllGlobals();
});

function card(label: string) {
  return screen.getByText(label).parentElement as HTMLElement;
}

describe("Pricing overview", () => {
  it("shows the cards, the POS note, the run button and the recent runs", async () => {
    logIn();
    mockFetch({
      "GET /api/v1/auth/me": STORE_ADMIN,
      "GET /api/v1/pricing/summary": { ...SUMMARY, stale: true },
      "GET /api/v1/pricing/runs": [DONE_RUN],
    });

    renderAt("/pricing");

    expect(await screen.findByText("Average margin", {}, FIRST_LOAD)).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Pricing", level: 1 })).toBeInTheDocument();
    expect(within(card("Average margin")).getByText("18.4%")).toBeInTheDocument();
    expect(within(card("Products below your minimum margin")).getByText("7")).toBeInTheDocument();
    expect(within(card("Open cost alerts")).getByText("3")).toBeInTheDocument();
    expect(within(card("Suggestions waiting")).getByText("14")).toBeInTheDocument();
    expect(screen.getByText("Retailyst never changes prices in your POS.")).toBeInTheDocument();
    expect(screen.getByText(/New sales since the last run/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Run pricing now" })).toBeEnabled();
    expect(await screen.findByRole("table", { name: "Recent runs" })).toBeInTheDocument();

    const tabs = screen.getByRole("navigation", { name: "Pricing" });
    expect(within(tabs).getByRole("link", { name: "Price suggestions" })).toBeInTheDocument();
    expect(within(tabs).getByRole("link", { name: "Price rules and tax" })).toBeInTheDocument();
  });

  it("asks for sales and cost prices first when the store has no sales", async () => {
    logIn();
    mockFetch({
      "GET /api/v1/auth/me": STORE_ADMIN,
      "GET /api/v1/pricing/summary": {
        ...SUMMARY,
        data_up_to: null,
        last_run: null,
        latest_done: null,
        margins: null,
      },
    });

    renderAt("/pricing");

    expect(
      await screen.findByText("Upload sales and products with cost prices first", {}, FIRST_LOAD),
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Upload sales and products" })).toHaveAttribute(
      "href",
      "/data/upload",
    );
  });

  it("shows the message when a run is already going", async () => {
    logIn();
    mockFetch({
      "GET /api/v1/auth/me": STORE_ADMIN,
      "GET /api/v1/pricing/summary": SUMMARY,
      "GET /api/v1/pricing/runs": [DONE_RUN],
      "POST /api/v1/pricing/runs": () =>
        jsonResponse(
          { detail: "A pricing run is already going for this store. Please wait." },
          409,
        ),
    });

    renderAt("/pricing");
    await userEvent.click(
      await screen.findByRole("button", { name: "Run pricing now" }, FIRST_LOAD),
    );

    expect(
      await screen.findByText("A pricing run is already going for this store. Please wait."),
    ).toBeInTheDocument();
  });
});
