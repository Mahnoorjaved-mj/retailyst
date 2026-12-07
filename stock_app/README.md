# Stock

Stock forecasts how much of each product each branch will sell. It uses the forecast to build a reorder list, warn about stock-outs and find dead stock. The main model is LightGBM, with seasonal naive and ETS as baselines.

## Folders

| Folder | What goes here |
|--------|----------------|
| `backend/` | API routes (`router.py`) and app logic |
| `frontend/` | App pages (`pages/`) and routes (`routes.tsx`), reached with the `@stock` alias |
| `docs/` | App documentation |

## API prefix

`/api/v1/stock`

## Docs

- [docs/README.md](docs/README.md) – what the app does and how it works
- [docs/criteria.md](docs/criteria.md) – when it is done and how it is measured
- [docs/api.md](docs/api.md) – endpoints
- [docs/integrations.md](docs/integrations.md) – external services

## Status

Built in Phase 4: forecasts with seasonal naive, ETS and LightGBM (best model per item), reorder list with reasons, order settings, stock-out and dead stock alerts, fast and slow items, 7 screens, export and AI Assistant tools. Results: [docs/results.md](docs/results.md).
