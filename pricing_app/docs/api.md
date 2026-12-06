# Pricing API

Purpose: List the Pricing app endpoints.

All routes are under `/api/v1/pricing`. Every route uses `require_access("pricing", ...)`: store active → app on → feature on → user has the app → user has the branch (ADR 0010). The store ID comes from the logged-in user.

## Endpoints

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/api/v1/pricing/ping` | Bearer access token | Returns `{app: "pricing", status: "ok"}`. 401 without a valid token; 403 if the store is suspended, the app is off or the user lacks the app. |

## Planned endpoints

To be decided in Phase 5. Likely areas: margins, cost change alerts, price sensitivity, owner rules, suggestions, approval list, export.

Code: `pricing_app/backend/router.py`.
