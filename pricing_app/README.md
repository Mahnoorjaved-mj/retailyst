# Pricing

Pricing shows margins, warns about cost changes and measures price sensitivity with log-log regression. It suggests prices within the owner's rules, and the owner approves each one. It never changes POS prices by itself.

## Folders

| Folder | What goes here |
|--------|----------------|
| `backend/` | API routes (`router.py`) and app logic |
| `frontend/` | App pages (`pages/`) and routes (`routes.tsx`), reached with the `@pricing` alias |
| `docs/` | App documentation |

## API prefix

`/api/v1/pricing`

## Docs

- [docs/README.md](docs/README.md) – what the app does and how it works
- [docs/criteria.md](docs/criteria.md) – when it is done and how it is measured
- [docs/api.md](docs/api.md) – endpoints
- [docs/integrations.md](docs/integrations.md) – external services

## Status

Built in Phase 5: margins, cost change alerts, price sensitivity, price suggestions inside the owner's rules, accept / reject / export, 6 screens and AI Assistant tools. Results: [docs/results.md](docs/results.md).
