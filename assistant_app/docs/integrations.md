# AI Assistant Integrations

Purpose: List the external services the AI Assistant uses and give a short setup outline for each.

Full click-by-click steps are in the root [INTEGRATIONS.md](../../INTEGRATIONS.md).

## Services

| Service | Used for | Phase | Env vars |
|---------|----------|-------|----------|
| Google Gemini API | Main LLM with tool calling | 5 | `GEMINI_API_KEY`, `GEMINI_MODEL`, `LLM_PROVIDER` |
| Groq API | Fallback LLM with tool calling | 5 | `GROQ_API_KEY`, `GROQ_MODEL` |
| (both) | Timeout and monthly limit | 5 | `LLM_TIMEOUT_SECONDS`, `ASSISTANT_MONTHLY_QUESTIONS` |
| Meta WhatsApp Cloud API | Daily brief and alerts on WhatsApp | FYP-2 | `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_VERIFY_TOKEN` |

## Gemini (Phase 5)

1. Sign in to Google AI Studio (aistudio.google.com) with a Google account.
2. Click **Get API key → Create API key**.
3. Put it in `.env` as `GEMINI_API_KEY`. Default model: `GEMINI_MODEL=gemini-2.5-flash`.
4. Check on ai.google.dev/gemini-api/docs/models that the model still exists and supports function calling, and check the free limits (requests per minute and per day).

We call `POST https://generativelanguage.googleapis.com/v1beta/models/<model>:generateContent` with `functionDeclarations`. The key goes in the `x-goog-api-key` header.

## Groq (Phase 5)

1. Sign in at console.groq.com.
2. Click **API Keys → Create API Key**.
3. Put it in `.env` as `GROQ_API_KEY`. Default model: `GROQ_MODEL=llama-3.3-70b-versatile`.
4. Check on console.groq.com/docs/models that the model still exists and supports tool use, and check the free limits.

We call `POST https://api.groq.com/openai/v1/chat/completions` with `tools` (OpenAI format).

## Privacy

**On free tiers, providers may use the data you send to improve their products, so send only demo or public data.** We send only the question, a short system prompt (store name, date, currency, branch codes) and small tool results, never raw tables.

## Without keys

The assistant does not crash: the chat page says it is not set up, and `/ask` returns 503 with a clear message. The unit tests use a fake provider and need no keys.

## WhatsApp Cloud API (FYP-2)

Not built in Phase 5. Setup outline: see the root [INTEGRATIONS.md](../../INTEGRATIONS.md).

## Rules

- Never commit keys. Only `.env.example` with empty values is committed.
- Send only small tool results to the LLM, never raw tables.
- New service or env var: update this file, the root [INTEGRATIONS.md](../../INTEGRATIONS.md) and `.env.example`.
