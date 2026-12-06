# Pricing API

Purpose: List the Pricing app endpoints.

All routes are under `/api/v1/pricing` and need a logged-in user. The store ID comes from the token.

## Endpoints

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/api/v1/pricing/ping` | Bearer access token | Returns `{app: "pricing", status: "ok"}`. 401 without a valid token. |

## Planned endpoints

To be decided in Phase 5. Likely areas: margins, cost change alerts, price sensitivity, owner rules, suggestions, approval list, export.

Code: `apps/pricing/backend/router.py`.
