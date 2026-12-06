# AI Assistant

Purpose: Describe the AI Assistant app, which answers store questions in plain language using the store's own data.

## What it does

Owners and staff ask questions like "What were my sales last week?" or "Which items should I reorder in BR01?" in English or Urdu and get a short answer. Every number in the answer comes from our own code. The assistant only reads data: it never changes prices, orders or anything else.

## Who uses it

| Role | Uses it to |
|------|------------|
| Store admin | Ask about every branch and every app that is on for the store. |
| Staff | Ask about the apps and branches they were given. |

## Features

| Feature | Phase |
|---------|-------|
| Chat: answers with fixed read-only data tools (web) | 5 (basic, built) |
| Explain changes (why sales or margins moved) | FYP-2 |
| Daily brief and alerts | FYP-2 |
| WhatsApp delivery | FYP-2 |

Feature key: `assistant.chat`. `assistant.daily_brief` and `assistant.whatsapp` exist in the registry but are not used yet.

## How it works

1. The user types a question on the chat page (or clicks a suggested question).
2. The backend builds the list of tools this user may use: only tools of apps and features that are on for the store and that the user can open.
3. The question, a short system prompt (store name, today's date, currency, the user's branches, the rules) and the tool list go to the LLM (Gemini first, Groq as fallback).
4. The LLM asks for tools, for example `sales_summary(period="last_7_days", branch="BR01")`.
5. Our code turns names into IDs (products by fuzzy name match, branches by code or name), checks access (store, app, feature, branch) and runs the tool on the user's own store.
6. The result goes back to the LLM as small JSON: rounded numbers, at most 15 rows, no IDs.
7. Steps 4 to 6 repeat at most 5 tool calls; then the LLM must answer.
8. The answer is shown with a **Data used** note (tool, period, branch) and saved in `assistant_messages`.

```
question -> LLM -> tool calls -> our tools (access checked) -> small JSON -> LLM -> answer
```

## Tools

| Tool | App | Feature | What it returns |
|------|-----|---------|-----------------|
| `sales_summary` | core | - | Sales, bills, average bill, refunds for today, yesterday, last 7 days, last 30 days or this month, compared with the period before |
| `top_products` | core | - | Best-selling products of a period (quantity and sales value) |
| `bought_together` | Assortment | `assortment.recommendations` | Products bought with one product |
| `top_pairs` | Assortment | `assortment.bought_together` | Strongest product pairs |
| `top_bundles` | Assortment | `assortment.bundles` | Bundle ideas |
| `product_forecast` | Stock | `stock.forecast` | Expected units for the next 7, 14 or 30 days |
| `reorder_list` | Stock | `stock.reorder_list` | Products to order now |
| `stock_out_soon` | Stock | `stock.stockout_alerts` | Products that will run out before the next delivery |
| `dead_stock` | Stock | `stock.dead_stock` | Products with stock but no sales for 60 days |
| `margins` | Pricing | `pricing.margin_view` | Margin per product (last 90 days) |
| `low_margin_products` | Pricing | `pricing.margin_view` | Products below the minimum margin |
| `price_suggestions` | Pricing | `pricing.suggestions` | Price changes waiting for a decision |
| `cost_increases` | Pricing | `pricing.cost_alerts` | Recent cost increases |

Sales rules (`core/backend/sales_tools.py`): days are in the store's time zone; "last 7 days" and "last 30 days" are full days ending yesterday; "today" and "this month" are not finished yet and say so. Refund bills are left out of sales, bills, average bill and top products (like Pricing); their value is shown on its own as `refunds`, and `net_sales` = sales - refunds. A line's value is quantity x price - line discount.

Other apps' tool modules are imported only when needed. If one is missing or fails, its tools are not offered (or the tool tells the model "not available") and the rest of the assistant still works.

## Limits

| Limit | Value |
|-------|-------|
| Tool calls per question | 5 |
| Rows per tool result sent to the LLM | 15 |
| Question length | 500 characters |
| Answered questions per store per month | `ASSISTANT_MONTHLY_QUESTIONS` (300), or `assistant_settings.monthly_questions` for one store. Failed questions do not count. Over the limit: 429 |
| Provider timeout | `LLM_TIMEOUT_SECONDS` (30) |

## Errors

| Case | What the user sees |
|------|--------------------|
| No API key | "The AI assistant is not set up yet: there is no Gemini or Groq API key. Ask your administrator to add one." (503; the input is disabled) |
| Rate limit, timeout or 5xx on one provider | Nothing: the other provider answers (if its key is set) |
| Both providers fail | "The AI service is busy or not set up. Please try again later." (503) |
| Monthly limit reached | "Your store has used all N AI Assistant questions for this month. The limit starts again on ..." (429) |
| Chat feature off | 403, "This feature is turned off" page |

## Privacy

- The model sees only the question, the system prompt and small tool results, never raw tables.
- A user sees only their own chat history. Tools use the store and branches of the logged-in user.
- On free tiers, providers may use the data you send to improve their products, so send only demo or public data.

## Code

| File | What |
|------|------|
| `backend/llm/` | LLM adapter: `gemini.py`, `groq.py`, `fake.py` (tests), `client.py` (fallback) |
| `backend/registry.py` | Tool list, JSON schemas, which tools are offered, running a tool, small results |
| `backend/resolve.py` | Product and branch names to IDs |
| `backend/service.py` | Question loop, system prompt, monthly limit, history |
| `backend/suggest.py` | Suggested questions |
| `backend/router.py` | API |
| `frontend/pages/ChatPage.tsx` | Chat page; `frontend/markdown.ts` and `components/Markdown.tsx` show answers safely |
| `eval/` | Test set (`questions.json`) and the code that computes the correct answers |

## Other docs

- [decisions.md](decisions.md) – choices made for this app
- [criteria.md](criteria.md) – when it is done and how it is measured
- [api.md](api.md) – endpoints
- [integrations.md](integrations.md) – Gemini and Groq
- [results.md](results.md) – evaluation results
- ADR [0019](../../docs/decisions/0019-ai-assistant-tool-calling.md)
