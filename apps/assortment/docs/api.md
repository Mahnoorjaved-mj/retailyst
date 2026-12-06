# Assortment API

Purpose: List the Assortment app endpoints.

All routes are under `/api/v1/assortment` and need a logged-in user. The store ID comes from the token.

## Endpoints

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/api/v1/assortment/ping` | Bearer access token | Returns `{app: "assortment", status: "ok"}`. 401 without a valid token. |

## Planned endpoints

To be decided in Phase 3. Likely areas: frequent item sets, bundles, recommendations for a product, shelf suggestions, branch comparison, seasonal view.

Code: `apps/assortment/backend/router.py`.
