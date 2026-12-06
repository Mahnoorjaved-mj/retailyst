# Assortment

Purpose: Describe the Assortment app ("Products bought together"): which products sell together and how to use that on shelves and in bundles.

## What it does

Assortment studies past bills to find products that customers buy together. It turns this into rules, recommendations, bundles and shelf ideas, and compares branches and months.

## Who uses it

| Role | Uses it to |
|------|------------|
| Store admin | Plan bundles and promotions, compare branches, start an analysis. |
| Staff (category or branch manager) | Decide shelf placement and which items to keep together (only their branches). |

## Screens

| Tab | Shows | Feature switch |
|-----|-------|----------------|
| Overview | Bills analysed, strong pairs found, last run, data up to, top 5 pairs, **Run analysis now** | (app) |
| Bought together | Rules with a plain-language line ("62% of bills with Tea also have Sugar"), mode Strong / Medium / All, Expert toggle (support, confidence, lift and own thresholds), filters, CSV and Excel export | `assortment.bought_together` |
| Recommendations | Search a product, see the top 5 products bought with it | `assortment.recommendations` |
| Bundles | Groups of 2–3 products bought together, with how often and why | `assortment.bundles` |
| Shelf suggestions | "Place chips near cold drinks: bought together in 18% of chip bills" (different categories only) | `assortment.shelf_suggestions` |
| Branch comparison | One pair's support, confidence and lift per branch (bar chart) | `assortment.branch_comparison` |
| Seasonal view | Support of the top pairs per month (line chart; needs 2+ months) | `assortment.seasonal_view` |

A tab is hidden when its feature is switched off for the store. Staff see only the branches they were given.

## How it works

1. Sales come from Data Hub uploads or the POS webhook. New sales mark the results **stale** (ADR 0014).
2. **Baskets:** one basket per bill (store, branch, bill number). Refund bills and lines with zero or negative quantity are left out. Period: last 30, 90 or 365 days (counted back from the last day with sales) or custom; one branch or all.
3. **Mining:** products below the minimum support are dropped, the baskets become a sparse one-hot table, and **FP-Growth** (mlxtend) finds item sets of up to 3 products. **Apriori** is the baseline (evaluation only).
4. **Rules:** support, confidence, lift and bills count, ranked by lift, then confidence.
5. **Saved** per run (at most 5,000 rules and 1,000 item sets; last 3 runs per store and branch; ADR 0015).
6. A run starts with **Run analysis now** or automatically every 15 minutes when the store's data is stale. One run at a time per store.
7. Fewer than **500 bills** in the period: "not enough data" instead of weak rules.

### Modes

| Mode | Min support | Min confidence | Min lift |
|------|-------------|----------------|----------|
| Strong | 2% | 50% | 1.5 |
| Medium | 1% | 30% | 1.2 |
| All | 0.5% | 20% | 1.0 |
| Expert | your values | your values | your values |

## Data it needs

- Sales bills with bill numbers, branch and products (from core).
- Product names and categories (categories are needed for shelf suggestions).
- At least 500 bills in the chosen period; at least 2 months for the seasonal view.

## Code

| Part | File |
|------|------|
| Baskets | `backend/baskets.py` |
| FP-Growth / Apriori | `backend/mining.py` |
| Rules, bundles, modes | `backend/rules.py` |
| Runs, caps, background run | `backend/service.py` |
| Recommendations, shelf, branch, seasonal | `backend/recommend.py` |
| Read-only tools for the AI Assistant | `backend/tools.py` |
| API | `backend/router.py` |
| Screens | `frontend/` |
| Evaluation | `ml/eval/assortment_eval.py` → [results.md](results.md) |

## Existing work

The old Assortment dashboard was not available (no path or link was given), so the app was built from scratch in Phase 3. See `PROGRESS.md`.

## Phase

Built in Phase 3 (planned 28 Dec 2026 – 10 Jan 2027).

## Other docs

- [decisions.md](decisions.md) – choices made for this app
- [criteria.md](criteria.md) – when it is done and how it is measured
- [api.md](api.md) – endpoints
- [results.md](results.md) – evaluation numbers
- [integrations.md](integrations.md) – external services
