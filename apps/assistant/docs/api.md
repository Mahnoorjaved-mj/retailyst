# AI Assistant API

Purpose: List the AI Assistant app endpoints.

All routes are under `/api/v1/assistant` and need a logged-in user. The store ID comes from the token.

## Endpoints

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/api/v1/assistant/ping` | Bearer access token | Returns `{app: "assistant", status: "ok"}`. 401 without a valid token. |

## Planned endpoints

To be decided in Phase 5. Likely areas: ask a question, list available tools.

Daily brief and WhatsApp webhook endpoints: To be decided in FYP-2.

Code: `apps/assistant/backend/router.py`.
