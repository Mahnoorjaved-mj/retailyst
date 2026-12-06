# Core (parent platform)

Core is the base that every Retailyst app runs on. It handles login, stores, branches, users and access checks. It also brings data in through the Data Hub (file uploads) and, from Phase 3, the POS webhook.

## Folders

| Folder | What goes here |
|--------|----------------|
| `backend/` | Settings, database, security, models, schemas and API routers |
| `frontend/` | Vite root: login page, main layout, routing, admin pages |
| `scripts/` | Command-line scripts, e.g. `seed_super_admin.py` |
| `docs/` | Core documentation |

## API prefixes

`/api/v1/auth`, `/api/v1/admin`, `/api/v1/store`, `/api/v1/data`, `/api/v1/health`

## Docs

- [docs/README.md](docs/README.md) – what core does and how it works
- [docs/criteria.md](docs/criteria.md) – when it is done and how it is measured
- [docs/api.md](docs/api.md) – endpoints
- [docs/integrations.md](docs/integrations.md) – external services

## Status

- Phase 1: done – login with access and refresh tokens.
- Phase 2: done – stores, branches, users, access control, invites and password reset, Data Hub (upload, checks, report, product matching, readiness).
