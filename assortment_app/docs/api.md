# Assortment API

Purpose: List the Assortment app endpoints.

All routes are under `/api/v1/assortment`. Every route uses `require_access("assortment", ...)`: store active → app on → feature on → user has the app → user has the branch (ADR 0010). The store ID comes from the logged-in user.

## Endpoints

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/api/v1/assortment/ping` | Bearer access token | Returns `{app: "assortment", status: "ok"}`. 401 without a valid token; 403 if the store is suspended, the app is off or the user lacks the app. |

## Planned endpoints

To be decided in Phase 3. Likely areas: frequent item sets, bundles, recommendations for a product, shelf suggestions, branch comparison, seasonal view.

Code: `assortment_app/backend/router.py`.
