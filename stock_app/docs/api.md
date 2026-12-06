# Stock API

Purpose: List the Stock app endpoints.

All routes are under `/api/v1/stock` and need a Bearer access token. Every route uses `require_access("stock", <feature>, "branch_id")`: store active → app on → feature on → user has the app → user has the branch (ADR 0010). The store ID always comes from the logged-in user. A Super Admin gets 403 ("Open the app as a store user").

`branch_id` (optional query) limits a list to one branch. Without it, lists show every branch the user may see (all branches for a Store Admin).

## Endpoints

| Method | Path | Feature | Description |
|--------|------|---------|-------------|
| GET | `/ping` | (app) | `{app: "stock", status: "ok"}` |
| POST | `/runs` | (app) | Start a forecast in the background. 202 with the run. 409 if one is already queued or running for the store |
| GET | `/runs` | (app) | The last 10 runs of the store |
| GET | `/runs/latest` | (app) | The newest run (any status) or `null` |
| GET | `/summary?branch_id=` | (app) | `items_to_reorder`, `running_out_soon`, `dead_stock_items`, `dead_stock_value`, `currency`, `forecast_wape` (backtest WAPE of the chosen models, all items), `last_run`, `latest_done`, `running`, `data_up_to`, `forecast_from`, `has_stock`, `stale`, `min_days` |
| GET | `/order-settings` | (app) | Store delivery days and safety days (defaults 3 and 2), category and product rules, `can_edit`, categories, fixed rules (60 dead-stock days, 30-day horizon) |
| PUT | `/order-settings` | (app), Store Admin only | Replace the settings: `{delivery_days, safety_days, rules: [{level: "category"\|"product", category, product_id, delivery_days, safety_days, safety_qty}]}`. 403 for staff, 422 for an unknown product or a repeated category/product |
| GET | `/products?search=` | `stock.forecast` | Up to 20 products by name or SKU |
| GET | `/forecast?product_id=&branch_id=&days=` | `stock.forecast` | `history` (last 8 weeks, net units per day), `forecast` (`days` = 1–30, default 30: date, value, low, high), `model`, `wape`, `confidence`, `total`, `branches` (model, WAPE and confidence per branch). Without `branch_id` the branches are added up. 404 before the first forecast |
| GET | `/reorder-list?branch_id=&category=&search=&show_all=&page=&page_size=` | `stock.reorder_list` | Items with reorder quantity > 0 (or all with `show_all=true`), most urgent first: product, branch, stock on hand, average daily forecast, delivery days, forecast during delivery, safety stock, reorder qty, days of cover, reason. `page_size` up to 200 |
| GET | `/reorder-list/export.csv` | `stock.reorder_list` | Same filters, as CSV (UTF-8 with BOM for Excel) |
| GET | `/reorder-list/export.xlsx` | `stock.reorder_list` | Same filters, as an Excel file |
| GET | `/alerts?branch_id=` | `stock.stockout_alerts` | Open "running out soon" alerts: stock, days of cover, delivery days, daily forecast, reorder qty, reason |
| GET | `/dead-stock?branch_id=` | `stock.dead_stock` | `days` (60), `currency`, `total_value`, items with stock, last sale, days without sales, cost price, money stuck |
| GET | `/velocity?branch_id=` | `stock.velocity` | `days` (28), `counts` per group, items with units per day, sales per day and `class` (`fast`, `middle`, `slow`) |
| GET | `/branches` | (app) | Branches the user may pick |

Result routes (`/forecast`, `/reorder-list`, exports, `/alerts`, `/dead-stock`) answer 404 "No forecast yet" until the first run is done. `/velocity` reads the sales directly and works without a run.

## Errors

- 401: no or expired token.
- 403: store suspended, app or feature off, no access to the app or the branch, Super Admin, or a staff user saving order settings.
- 404: no forecast yet, or product not found.
- 409: a forecast is already running for the store.
- 422: bad query or body.

Code: `stock_app/backend/router.py`.
