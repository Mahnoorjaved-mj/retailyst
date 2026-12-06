# AI Assistant Decisions

Purpose: Record choices made for the AI Assistant app, with the date and the reason.

Project-wide decisions are in [docs/decisions](../../docs/decisions/README.md), especially [0006 – Gemini and Groq free LLMs](../../docs/decisions/0006-gemini-and-groq-free-llms.md) and [0019 – AI Assistant tool calling](../../docs/decisions/0019-ai-assistant-tool-calling.md).

| Date | Decision | Reason |
|------|----------|--------|
| 2026-12-06 | Use tool calling with a fixed set of read-only data tools. | Answers are based on real data and the model cannot change anything. |
| 2026-12-06 | Numbers always come from our code, never from the model. | LLMs can invent numbers. Our tools return exact values that we can test. |
| 2026-12-06 | The model never writes SQL. | Prevents wrong queries, data leaks between stores and data changes. |
| 2026-12-06 | Gemini is the main LLM; Groq is the fallback. Both free keys. | Free, both support tool calling, two providers cover rate limits and outages. |
| 2026-12-06 | Tools always use the store ID and access from the token. | The assistant can only see what the user is allowed to see. |
| 2026-12-06 | Send only small tool results to the LLM, not raw tables. | Less store data leaves the system and fewer tokens are used. |
| 2026-12-07 | 13 tools: `sales_summary`, `top_products` (new, `core/backend/sales_tools.py`), 3 Assortment, 4 Stock, 4 Pricing. | Covers the common owner questions with tools that already exist in the apps. |
| 2026-12-07 | Default models: Gemini `gemini-2.5-flash`, Groq `llama-3.3-70b-versatile`. | Both are on the free tiers, support tool calling and are fast. Model names change often, so they are settings (`GEMINI_MODEL`, `GROQ_MODEL`) and **must be checked on the providers' model pages** (see INTEGRATIONS.md) before a demo. |
| 2026-12-07 | Plain REST with `httpx`, no provider SDKs. | One small dependency, easy to test with a fake transport, same code style for both providers. |
| 2026-12-07 | Fallback once to the other provider on 429, timeout or 5xx; the rest of the question stays there. Other errors (bad key, bad request) are not retried. | Covers free-tier limits without doubling the calls. |
| 2026-12-07 | Messages: "not set up" when no key; "The AI service is busy or not set up. Please try again later." when both fail. HTTP 503. | Clear for the user; never a crash. |
| 2026-12-07 | At most 5 tool calls per question; results rounded, 15 rows at most, IDs removed. | Bounds time, tokens and the data that leaves the system. |
| 2026-12-07 | Products by fuzzy name (RapidFuzz WRatio 90+, clearly ahead); otherwise the model asks the user which one. Branches by code or name. | Users write names, not IDs; a wrong guess would give a wrong answer. |
| 2026-12-07 | Answer language: the user's language (Urdu script, Roman Urdu or English). | Owners in Pakistan often write in Urdu or Roman Urdu. |
| 2026-12-07 | Chat history is saved (`assistant_messages`) and shown only to its own user. The last 3 questions and answers of a chat are sent with a new question. | Follow-up questions work; usage can be counted; privacy between users. |
| 2026-12-07 | Monthly limit of answered questions per store: 300 by default (`ASSISTANT_MONTHLY_QUESTIONS`), per-store override in `assistant_settings`. Failed questions do not count. | Protects the free quotas. |
| 2026-12-07 | Sales periods use the store's time zone; "last 7/30 days" end yesterday; refund bills are left out of sales and shown as `refunds`. | Same rule as Pricing; full days compare fairly. |
| 2026-12-07 | Phase 5 is web only. No WhatsApp, no daily brief, no "explain why". | These are FYP-2. |

## Open questions

| Question | When |
|----------|------|
| Real-provider accuracy (target 85%) | When GEMINI_API_KEY / GROQ_API_KEY are added (`ml/eval/assistant_eval.py`) |
| Daily brief time and content | To be decided in FYP-2 |
