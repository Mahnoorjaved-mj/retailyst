# Assortment

Assortment finds products that customers buy together in the same bill. It turns this into bundles, recommendations and shelf suggestions, and compares branches. The main method is FP-Growth, with Apriori as a baseline.

## Folders

| Folder | What goes here |
|--------|----------------|
| `backend/` | API routes (`router.py`) and app logic |
| `frontend/` | App pages (`pages/`) and routes (`routes.tsx`), reached with the `@assortment` alias |
| `docs/` | App documentation |

## API prefix

`/api/v1/assortment`

## Docs

- [docs/README.md](docs/README.md) – what the app does and how it works
- [docs/criteria.md](docs/criteria.md) – when it is done and how it is measured
- [docs/api.md](docs/api.md) – endpoints
- [docs/integrations.md](docs/integrations.md) – external services

## Status

Placeholder page and `/ping` route only. Built in Phase 3.
