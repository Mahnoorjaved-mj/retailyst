# Stock API

Purpose: List the Stock app endpoints.

All routes are under `/api/v1/stock`. Every route uses `require_access("stock", ...)`: store active → app on → feature on → user has the app → user has the branch (ADR 0010). The store ID comes from the logged-in user.

## Endpoints

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/api/v1/stock/ping` | Bearer access token | Returns `{app: "stock", status: "ok"}`. 401 without a valid token; 403 if the store is suspended, the app is off or the user lacks the app. |

## Planned endpoints

To be decided in Phase 4. Likely areas: forecasts per product and branch, reorder list, stock-out alerts, dead stock.

Code: `stock_app/backend/router.py`.
