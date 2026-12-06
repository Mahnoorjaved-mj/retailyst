# Assortment

Purpose: Describe the Assortment app, which shows which products sell together and how to use that on shelves and in bundles.

## What it does

Assortment studies past bills to find products that customers buy together. It turns this into bundles, recommendations and shelf suggestions, and compares branches.

## Who uses it

| Role | Uses it to |
|------|------------|
| Store admin | Plan bundles and promotions, compare branches. |
| Staff (category or branch manager) | Decide shelf placement and which items to keep together. |

## Features in FYP scope

| Feature | Description |
|---------|-------------|
| Bought together | Pairs and sets of products often in the same bill. |
| Bundles | Suggested product bundles with support and lift. |
| Recommendations | Top 5 "customers also buy" items for a product. |
| Shelf suggestions | Products to place near each other. |
| Branch comparison | How buying patterns differ between branches. |
| Seasonal view | Patterns by month, season or event (e.g. Ramadan, Eid). |

## How it works

1. Core provides sales bills (from Data Hub uploads or the POS webhook).
2. The app groups sale lines by bill.
3. FP-Growth finds frequent item sets. Apriori runs as a baseline.
4. Association rules are scored with support, confidence and lift.
5. Results are saved per store and branch.
6. The dashboard shows bundles, recommendations and branch comparisons.

## Data it needs

- Sales lines: bill ID, date and time, branch code, product, quantity.
- Product list with names and categories.
- At least a few months of bills for useful patterns.

## Existing work

An existing Assortment dashboard (FastAPI + React + PostgreSQL, FP-Growth) will be moved into this folder in Phase 3.

## Phase

Built in Phase 3 (28 Dec 2026 – 10 Jan 2027). Phase 1 has a placeholder page and `/ping` route only.

## Other docs

- [decisions.md](decisions.md) – choices made for this app
- [criteria.md](criteria.md) – when it is done and how it is measured
- [api.md](api.md) – endpoints
- [integrations.md](integrations.md) – external services
