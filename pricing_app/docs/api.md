# Pricing API

Purpose: List the Pricing app endpoints.

All routes are under `/api/v1/pricing` and need a Bearer access token. Every route uses `require_access("pricing", <feature>)`: store active → app on → feature on → user has the app (ADR 0010), and the user must be a store user (403 otherwise). The store ID always comes from the logged-in user; other stores' rows are never returned (404 for their IDs).

Pricing is store-wide (one price in all branches), so there is no `branch_id` filter. **No endpoint changes prices in a POS.**

Money values are numbers in the store's currency. "Net" = without tax.

## Endpoints

| Method | Path | Feature | Description |
|--------|------|---------|-------------|
| GET | `/ping` | (app) | `{app: "pricing", status: "ok"}` |
| POST | `/runs` | (app) | Start a run in the background. 202 with the run. **409** if a run is already queued or running for the store |
| GET | `/runs` | (app) | Last 10 runs |
| GET | `/runs/latest` | (app) | Latest run of any status, or `null` |
| GET | `/summary` | (app) | Overview: `data_up_to`, `stale`, `running`, `last_run`, `latest_done`, `min_margin_pct`, `tax_mode`, `currency`, `margins` (`average_margin_pct`, `products`, `below_min_margin`, `negative`, `without_cost`), `open_cost_alerts`, `suggestions_waiting`, `accepted_waiting_export`. A part whose feature is off is `null` |
| GET | `/rules` | `pricing.suggestions` | `min_margin_pct`, `max_change_pct`, `rounding`, `rounding_options`, `max_prices` (product_id, name, sku, max_price), `tax_mode`, `gst_rate_pct`, `currency`, `can_edit`, `updated_at`. Defaults when never saved: 10, 10, `none` |
| PUT | `/rules` | `pricing.suggestions` | **Store Admin only** (403 otherwise). Body `{min_margin_pct (0–99.99), max_change_pct (>0–100), rounding ("none", "end_9", "nearest_5", "nearest_10"), max_prices: [{product_id, max_price}]}`. The list replaces the old one. 422 for bad values or products of another store. Audit log `pricing.rules_update` |
| GET | `/margins` | `pricing.margin_view` | Margin per product over the last 90 days of data, lowest first. Query: `category`, `search`, `low_only`, `page`, `page_size` (≤ 200). Item: product_id, name, sku, category, qty, revenue, net_revenue, cost_price, cost_total, profit, avg_price, margin_pct, status (`ok`, `low`, `negative`, `no_cost`) |
| GET | `/margins/categories` | `pricing.margin_view` | Per category: products, net_revenue, profit, margin_pct, status |
| GET | `/cost-alerts` | `pricing.cost_alerts` | Open alerts (add `include_resolved=true` for all): product, old_cost, new_cost, change_pct, changed_on, current_price, price_to_keep_margin, created_at, resolved_at |
| POST | `/cost-alerts/{id}/resolve` | `pricing.cost_alerts` | Mark an alert as done |
| GET | `/elasticity` | `pricing.price_sensitivity` | Without `product_id`: every saved elasticity of the latest finished run (product, value, r2, points, source `own` or `category`); 404 if no run yet. With `product_id`: weekly `points` (week_start, price, qty, promo) for up to 104 weeks and the product's `elasticity` (or `null`) |
| GET | `/suggestions` | `pricing.suggestions` | Query `status` = `new` (default), `accepted`, `rejected`, `exported` or `all`; `page`, `page_size`. Reply has `can_approve` and items: product, current_price, cost, suggested_price, change_pct, elasticity, elasticity_source, reason, expected_qty_change_pct, expected_profit_change (per week, net), status, decided_at |
| POST | `/suggestions/{id}/accept` | `pricing.suggestions` | Needs "can approve" (Store Admins always). 409 if already exported |
| POST | `/suggestions/{id}/reject` | `pricing.suggestions` | Same as accept |
| POST | `/suggestions/bulk` | `pricing.suggestions` | Body `{ids: [...], action: "accept" \| "reject"}` (1–1,000 IDs). Reply `{changed, skipped}`; exported ones and other stores' IDs are skipped |
| GET | `/suggestions/export.csv` | `pricing.suggestions` | Accepted prices for the POS: `SKU, Product, Old price, New price` (UTF-8 with BOM). Marks them `exported`. `include_exported=true` also lists prices exported before (latest per product). Needs "can approve". Audit log `pricing.export` |
| GET | `/suggestions/export.xlsx` | `pricing.suggestions` | Same as CSV, as an Excel file |
| GET | `/products?search=` | (app) | Up to 20 active products (id, name, sku, category, cost_price) for pickers |

## Errors

| Code | When |
|------|------|
| 401 | No or expired token |
| 403 | Store suspended, app or feature off, user does not have the app, not a store user, rules change by a non Store Admin, approve or export without "can approve" |
| 404 | ID of another store or unknown; `/elasticity` list before the first finished run |
| 409 | A run is already going; deciding on an exported suggestion |
| 422 | Bad body or query values |

Code: `pricing_app/backend/router.py`.
