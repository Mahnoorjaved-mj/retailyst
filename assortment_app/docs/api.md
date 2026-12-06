# Assortment API

Purpose: List the Assortment app endpoints.

All routes are under `/api/v1/assortment`. Every route uses `require_access("assortment", <feature>, "branch_id")`: store active → app on → feature on → user has the app → user has the branch (ADR 0010). The store comes from the logged-in user. `branch_id` (optional) = one branch; empty = all branches.

## Endpoints

| Method | Path | Feature | Description |
|--------|------|---------|-------------|
| GET | `/summary` | app | Bills analysed, period, last run, data up to, stale flag, strong pairs count, top 5 pairs |
| POST | `/runs` | app | Start a run: `{period: 30d\|90d\|365d\|custom, start, end, branch_id, mode: strong\|medium\|all\|expert, min_support, min_confidence, min_lift}` (fractions; the three values are needed for expert). 202; 409 if a run is already queued or running |
| GET | `/runs` | app | Last 10 runs |
| GET | `/runs/latest` | app | Latest run (any status) or `null` |
| GET | `/rules` | bought_together | Filters `mode`, `product_id`, `category`, `min_lift`; `sort` = lift\|confidence\|support; `page`, `page_size`. Each rule has `text` ("62% of bills with Tea also have Sugar.") |
| GET | `/rules/export.csv`, `/rules/export.xlsx` | bought_together | Same filters, up to 5,000 rules |
| GET | `/products?search=` | recommendations | Product search (20 results) |
| GET | `/recommendations?product_id=` | recommendations | Top 5 products bought with it |
| GET | `/bundles` | bundles | Item sets of 2–3 products with support, lift and a short reason |
| GET | `/shelf-suggestions` | shelf_suggestions | Strong pairs in different categories, as placement actions |
| GET | `/branch-comparison?pair=A,B` | branch_comparison | Support, confidence, lift of a pair per branch (empty `pair` = top pair); also the top 10 pairs to choose from |
| GET | `/seasonal` | seasonal_view | Support per month for the top 5 pairs; `enough_months` false with fewer than 2 months |
| GET | `/branches` | app | Branches the user may pick |
| GET | `/ping` | app | `{app, status}` |

## Errors

| Code | When |
|------|------|
| 403 | Store suspended, app or feature off, no access to the app or branch, or a Super Admin (no store) |
| 404 | No finished analysis yet ("Run analysis now" first), or product not found |
| 409 | A run is already queued or running for the store |
| 422 | Bad input (for example expert mode without the three values) |

## For the AI Assistant (Phase 5)

`backend/tools.py`: `bought_together(db, user, product_id, branch_id=None)`, `top_pairs(db, user, branch_id=None, limit=10)`, `top_bundles(db, user, limit=5)`. Read-only, plain data, same access checks.
