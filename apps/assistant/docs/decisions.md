# AI Assistant Decisions

Purpose: Record choices made for the AI Assistant app, with the date and the reason.

Project-wide decisions are in [docs/decisions](../../../docs/decisions/README.md), especially [0006 – Gemini and Groq free LLMs](../../../docs/decisions/0006-gemini-and-groq-free-llms.md).

| Date | Decision | Reason |
|------|----------|--------|
| 2026-12-06 | Use tool calling with a fixed set of read-only data tools. | Answers are based on real data and the model cannot change anything. |
| 2026-12-06 | Numbers always come from our code, never from the model. | LLMs can invent numbers. Our tools return exact values that we can test. |
| 2026-12-06 | The model never writes SQL. | Prevents wrong queries, data leaks between stores and data changes. |
| 2026-12-06 | Gemini is the main LLM; Groq is the fallback. Both free keys. | Free, both support tool calling, two providers cover rate limits and outages. |
| 2026-12-06 | Tools always use the store ID and access from the token. | The assistant can only see what the user is allowed to see. |
| 2026-12-06 | Send only small tool results to the LLM, not raw tables. | Less store data leaves the system and fewer tokens are used. |
| 2026-12-06 | WhatsApp uses the Meta Cloud API test number in FYP-2. | Free for testing; a real business number is not needed for the FYP. |
| 2026-12-06 | Phase 1 has only a placeholder page and a `/ping` route. | The basic assistant is built in Phase 5. |

## Open questions

| Question | When |
|----------|------|
| Exact list of data tools | To be decided in Phase 5 |
| Answer language (English, Urdu, Roman Urdu) | To be decided in Phase 5 |
| Store chat history or not | To be decided in Phase 5 |
| Daily brief time and content | To be decided in FYP-2 |
