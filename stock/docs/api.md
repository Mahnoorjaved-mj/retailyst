# Stock API

Purpose: List the Stock app endpoints.

All routes are under `/api/v1/stock` and need a logged-in user. The store ID comes from the token.

## Endpoints

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/api/v1/stock/ping` | Bearer access token | Returns `{app: "stock", status: "ok"}`. 401 without a valid token. |

## Planned endpoints

To be decided in Phase 4. Likely areas: forecasts per product and branch, reorder list, stock-out alerts, dead stock.

Code: `apps/stock/backend/router.py`.
