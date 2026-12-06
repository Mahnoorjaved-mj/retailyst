import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { logIn, renderAt, STORE_ADMIN } from "@core/test/renderApp";
import { jsonResponse, mockFetch } from "@shared/test/mockFetch";

import { parseMarkdown } from "../markdown";

// The first wait is longer: the app loads each page on demand, which is slow on a cold start.
const FIRST_LOAD = { timeout: 5000 };

const USAGE = { used: 12, limit: 300, remaining: 288, resets_on: "2027-01-01", configured: true };
const SUGGESTIONS = ["What were my sales last week?", "Which items should I reorder in BR01?"];
const EMPTY_HISTORY = { conversation_id: null, messages: [] };

afterEach(() => {
  vi.unstubAllGlobals();
});

function baseRoutes(extra: Record<string, unknown> = {}) {
  return {
    "GET /api/v1/auth/me": STORE_ADMIN,
    "GET /api/v1/assistant/usage": USAGE,
    "GET /api/v1/assistant/history": EMPTY_HISTORY,
    "GET /api/v1/assistant/suggested-questions": SUGGESTIONS,
    ...extra,
  };
}

describe("AI Assistant chat", () => {
  it("renders the chat with suggestions and the questions left", async () => {
    logIn();
    mockFetch(baseRoutes());

    renderAt("/assistant");

    const heading = await screen.findByRole(
      "heading",
      { name: "AI Assistant", level: 1 },
      FIRST_LOAD,
    );
    expect(heading.parentElement).toHaveTextContent("Ask anything about your store");
    expect(await screen.findByText("288 of 300 questions left this month")).toBeInTheDocument();
    const chips = await screen.findByRole("group", { name: "Suggested questions" });
    expect(within(chips).getAllByRole("button")).toHaveLength(2);
    expect(screen.getByLabelText("Your question")).toBeEnabled();
  });

  it("sends a suggested question and shows the answer, a table and the data used", async () => {
    logIn();
    const answer = [
      "Sales for **the last 7 days**, all branches:",
      "",
      "| Branch | Sales (PKR) |",
      "|---|---|",
      "| Gulshan | 1,250,000 |",
      "| DHA | 980,500 |",
    ].join("\n");
    const fetchSpy = mockFetch(
      baseRoutes({
        "POST /api/v1/assistant/ask": {
          id: "m-1",
          conversation_id: "c-1",
          answer,
          tools_used: [{ tool: "sales_summary", period: "last_7_days", branch: "All branches" }],
          provider: "gemini",
          remaining_this_month: 287,
        },
      }),
    );

    renderAt("/assistant");
    await userEvent.click(
      await screen.findByRole("button", { name: "What were my sales last week?" }, FIRST_LOAD),
    );

    const table = await screen.findByRole("table");
    expect(within(table).getByRole("columnheader", { name: "Sales (PKR)" })).toBeInTheDocument();
    expect(within(table).getByRole("cell", { name: "980,500" })).toBeInTheDocument();
    expect(screen.getByText("the last 7 days").tagName).toBe("STRONG");
    expect(
      screen.getByText("Data used: Sales summary (last 7 days, All branches)"),
    ).toBeInTheDocument();

    const post = fetchSpy.mock.calls.find(([, init]) => init?.method === "POST");
    expect(JSON.parse(String(post?.[1]?.body))).toEqual({
      question: "What were my sales last week?",
      conversation_id: null,
    });
  });

  it("shows the limit message on 429", async () => {
    logIn();
    mockFetch(
      baseRoutes({
        "POST /api/v1/assistant/ask": () =>
          jsonResponse({ detail: "Your store has used all 300 AI Assistant questions." }, 429),
      }),
    );

    renderAt("/assistant");
    await userEvent.type(
      await screen.findByLabelText("Your question", {}, FIRST_LOAD),
      "Sales today?{enter}",
    );

    expect(
      await screen.findByText("Your store has used all 300 AI Assistant questions."),
    ).toBeInTheDocument();
  });

  it("explains when no AI key is set", async () => {
    logIn();
    mockFetch(baseRoutes({ "GET /api/v1/assistant/usage": { ...USAGE, configured: false } }));

    renderAt("/assistant");

    expect(await screen.findByText(/not set up yet/, {}, FIRST_LOAD)).toBeInTheDocument();
    expect(screen.getByLabelText("Your question")).toBeDisabled();
  });
});

describe("markdown reader", () => {
  it("keeps model text as plain text and reads tables and lists", () => {
    const blocks = parseMarkdown("<b>hi</b> **x**\n\n- one\n- two\n\n|a|b|\n|-|-|\n|1|2|");
    expect(blocks[0]).toEqual({
      kind: "paragraph",
      lines: [
        [
          { text: "<b>hi</b> ", bold: false },
          { text: "x", bold: true },
        ],
      ],
    });
    expect(blocks[1]).toMatchObject({ kind: "list", ordered: false });
    expect(blocks[2]).toMatchObject({ kind: "table", rows: [[[{ text: "1" }], [{ text: "2" }]]] });
  });
});
