# AI Assistant Integrations

Purpose: List the external services the AI Assistant uses and give a short setup outline for each.

Full click-by-click steps are in the root [INTEGRATIONS.md](../../../INTEGRATIONS.md).

## Services

| Service | Used for | Phase | Env vars |
|---------|----------|-------|----------|
| Google Gemini API | Main LLM with tool calling | 5 | `GEMINI_API_KEY` |
| Groq API | Fallback LLM with tool calling | 5 | `GROQ_API_KEY` |
| Meta WhatsApp Cloud API | Daily brief and alerts on WhatsApp | FYP-2 | `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_VERIFY_TOKEN` |

## Gemini (Phase 5)

1. Sign in to Google AI Studio with a Google account.
2. Create an API key.
3. Put it in `.env` as `GEMINI_API_KEY`.

Free limits (requests per minute and per day) can change. Check them in Google AI Studio.

## Groq (Phase 5)

1. Sign up at the Groq console.
2. Create an API key.
3. Put it in `.env` as `GROQ_API_KEY`.

## WhatsApp Cloud API (FYP-2)

1. Create a Meta developer account and a new app with WhatsApp.
2. Use the free test phone number Meta gives.
3. Add your own phone number as a test recipient.
4. Copy the temporary access token to `WHATSAPP_TOKEN` and the phone number ID to `WHATSAPP_PHONE_NUMBER_ID`.
5. Choose any secret string for `WHATSAPP_VERIFY_TOKEN` (used to verify our webhook).

The webhook needs a public URL. How we expose it before deployment: To be decided in FYP-2.

## Rules

- Never commit keys. Only `.env.example` with empty values is committed.
- Send only small tool results to the LLM, never raw tables.
- New service or env var: update this file, the root [INTEGRATIONS.md](../../../INTEGRATIONS.md) and `.env.example`.
