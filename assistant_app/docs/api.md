# AI Assistant API

Purpose: List the AI Assistant app endpoints.

All routes are under `/api/v1/assistant`. Every route uses `require_access("assistant", ...)`: store active → app on → feature on → user has the app → user has the branch (ADR 0010). The store ID comes from the logged-in user.

## Endpoints

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/api/v1/assistant/ping` | Bearer access token | Returns `{app: "assistant", status: "ok"}`. 401 without a valid token; 403 if the store is suspended, the app is off or the user lacks the app. |

## Planned endpoints

To be decided in Phase 5. Likely areas: ask a question, list available tools.

Daily brief and WhatsApp webhook endpoints: To be decided in FYP-2.

Code: `assistant_app/backend/router.py`.
