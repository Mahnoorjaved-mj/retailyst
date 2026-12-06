# 0019 – AI Assistant: tool calling, fallback and limits

Date: 2026-12-07
Status: Accepted

## Context

The AI Assistant answers store questions in plain language (Phase 5, web only). LLMs can invent numbers, and store data must not leak between stores or branches. We use free Gemini and Groq keys (ADR 0006), which have rate limits, and on free tiers the providers may use what we send to improve their products.

## Decision

1. **Tool calling only.** The model never writes SQL and never sees tables. It can ask for 13 fixed, read-only tools: `sales_summary` and `top_products` (core), 3 Assortment, 4 Stock and 4 Pricing tools. Our code runs them; numbers come only from tool results.
2. **Tools follow access.** A tool is offered only when its app and feature are on for the store and the user may open the app (`openable_apps`, `store_feature_switches`). Every tool checks access itself again, including the branch, so a branch the model "asks for" that the user may not see returns "You do not have access to this branch." The store always comes from the logged-in user.
3. **Names, not IDs.** The model passes product names and branch codes or names. Our resolver matches products with RapidFuzz (only clear matches; otherwise the model is told to ask the user).
4. **Small results.** Tool results are rounded, lists are cut to 15 rows, IDs are removed. At most **5 tool calls** per question; then the model must answer with what it has.
5. **Prompt rules.** Answer only about this store's data; use only tool numbers; say "I don't have that data" when a tool returns nothing; reply in the user's language (Urdu or English); short answers; always say the period and branch.
6. **Two providers, one fallback.** `LLM_PROVIDER` (default Gemini) is tried first. On 429, a timeout or a 5xx error, the same call is tried once on the other provider if its key exists. If that fails too: "The AI service is busy or not set up. Please try again later." No key at all: a clear "not set up" message, never a crash. Calls use plain REST with `httpx` (no SDKs).
7. **Default models:** `gemini-2.5-flash` and `llama-3.3-70b-versatile`. Both are free-tier models with tool calling. Model names change often, so they are settings and must be checked on the providers' model pages.
8. **Saved and limited.** Every question is saved in `assistant_messages` (tools used, provider, tokens, time, status). Each store has a monthly limit of answered questions (`ASSISTANT_MONTHLY_QUESTIONS`, default 300, per-store override in `assistant_settings`). Over the limit: 429 with a clear message. A user only sees their own chats.

## Why

- Numbers from our code are correct and testable; the model only chooses tools and writes words.
- Checking access in the tool list and again inside each tool means a wrong or tricked model still cannot read data the user may not see.
- Two free providers keep the assistant working when one hits its free limit.
- A monthly limit protects the free quotas and shows usage per store.

## Consequences

- The quality depends on the model picking the right tool; this is measured with a 25-question test set (target 85% correct, `ml/eval/assistant_eval.py`).
- Questions and small results are sent to Google or Groq. On free tiers they may be used to improve the providers' products, so only demo or public data should be used.
- New tools must be added to `assistant_app/backend/registry.py` with their app and feature.
- Explanations ("why did sales drop"), the daily brief and WhatsApp are FYP-2.
