import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { logIn, renderAt, STORE_ADMIN } from "@core/test/renderApp";
import { jsonResponse, mockFetch } from "@shared/test/mockFetch";

import { CHIPS, SUMMARY, TEA, suggestionPage } from "../test/fixtures";

const FIRST_LOAD = { timeout: 5000 };

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("Price suggestions", () => {
  it("lists suggestions with the reason, the effect and the elasticity source", async () => {
    logIn();
    mockFetch({
      "GET /api/v1/auth/me": STORE_ADMIN,
      "GET /api/v1/pricing/summary": SUMMARY,
      "GET /api/v1/pricing/suggestions": suggestionPage([TEA, CHIPS]),
    });

    renderAt("/pricing/suggestions");

    const table = await screen.findByRole("table", { name: "Price suggestions" }, FIRST_LOAD);
    expect(screen.getByText("Retailyst never changes prices in your POS.")).toBeInTheDocument();
    const teaRow = within(table).getByRole("button", { name: "Tapal Tea 950g" }).closest("tr")!;
    expect(within(teaRow).getByText("PKR 500")).toBeInTheDocument();
    expect(within(teaRow).getByText("PKR 515")).toBeInTheDocument();
    expect(within(teaRow).getByText("+3%")).toBeInTheDocument();
    expect(within(teaRow).getByText(/hardly change with price/)).toBeInTheDocument();
    expect(within(teaRow).getByText("+PKR 210.50 profit / week")).toBeInTheDocument();
    expect(within(teaRow).getByText("Own data")).toBeInTheDocument();
    const chipsRow = within(table).getByRole("button", { name: "Lays Masala 50g" }).closest("tr")!;
    expect(within(chipsRow).getByText("Category average")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Export CSV" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Export Excel" })).toBeInTheDocument();
  });

  it("accepts the selected suggestions in one go", async () => {
    logIn();
    const bulk = vi.fn((body: unknown) => body);
    mockFetch({
      "GET /api/v1/auth/me": STORE_ADMIN,
      "GET /api/v1/pricing/summary": SUMMARY,
      "GET /api/v1/pricing/suggestions": suggestionPage([TEA, CHIPS]),
      "POST /api/v1/pricing/suggestions/bulk": (_url: URL, init?: RequestInit) => {
        bulk(JSON.parse(String(init?.body)));
        return jsonResponse({ changed: 2, skipped: 0 });
      },
    });

    renderAt("/pricing/suggestions");
    await userEvent.click(await screen.findByRole("checkbox", { name: "Select all" }, FIRST_LOAD));
    expect(screen.getByText("2 selected")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Accept selected" }));

    expect(bulk).toHaveBeenCalledWith({ ids: ["s-tea", "s-chips"], action: "accept" });
  });

  it("hides the decision buttons for users who may not approve prices", async () => {
    logIn();
    mockFetch({
      "GET /api/v1/auth/me": STORE_ADMIN,
      "GET /api/v1/pricing/summary": SUMMARY,
      "GET /api/v1/pricing/suggestions": suggestionPage([TEA], false),
    });

    renderAt("/pricing/suggestions");

    expect(
      await screen.findByText(/ask your Store Admin to approve prices/, {}, FIRST_LOAD),
    ).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Accept Tapal Tea 950g" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Export CSV" })).not.toBeInTheDocument();
  });

  it("hides the tab and explains when the feature is turned off", async () => {
    logIn();
    mockFetch({
      "GET /api/v1/auth/me": STORE_ADMIN,
      "GET /api/v1/pricing/summary": SUMMARY,
      "GET /api/v1/pricing/suggestions": () =>
        jsonResponse({ detail: "The feature 'Price suggestions' is turned off." }, 403),
    });

    renderAt("/pricing/suggestions");

    expect(
      await screen.findByText("This feature is turned off for your store", {}, FIRST_LOAD),
    ).toBeInTheDocument();
    const tabs = screen.getByRole("navigation", { name: "Pricing" });
    expect(within(tabs).queryByRole("link", { name: "Price suggestions" })).not.toBeInTheDocument();
  });
});
