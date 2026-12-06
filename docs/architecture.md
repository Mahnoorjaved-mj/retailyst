# Architecture

Purpose: Describe how Retailyst is built, where code lives and how a request moves through the system.

## Style: modular monolith

- One backend: FastAPI. Entry file is `core/backend/main.py` (run `uvicorn core.backend.main:app`).
- One frontend: React + Vite. Vite root is `core/frontend`.
- One database: PostgreSQL on Neon.
- Code is split by app (core, assortment, stock, pricing, assistant), not by layer.
- Apps share the same process, the same database and the same login.

See [decisions/0001-modular-monolith.md](decisions/0001-modular-monolith.md) and [decisions/0002-folders-by-app.md](decisions/0002-folders-by-app.md).

## Folder map

```
retailyst/
  main.py                 FastAPI app; includes core routers and every app router
  requirements.txt        Python runtime packages
  requirements-dev.txt    Python test and lint packages
  pyproject.toml          Ruff and pytest settings
  pyproject.toml          Ruff, pytest and Alembic settings ([tool.alembic])
  package.json, vite.config.ts, tsconfig.json, eslint.config.js   frontend tooling
  core/                   parent platform
    backend/              config, database, security, deps, models, schemas, routers/
    frontend/             Vite root: login page, layout, routing
    scripts/              seed_super_admin.py
    docs/
  assortment/ stock/ pricing/ assistant/   one folder per child app, at the repo root
    backend/router.py     routes under /api/v1/<app>
    frontend/routes.tsx + pages/
    docs/
  shared/
    backend/              helpers used by more than one app
    frontend/             Button, Card, Input, Spinner, PageHeader, API client
  tests/                  conftest.py, helpers.py, core/, test_app_ping.py
  ml/                     notebooks, evaluation (data is git-ignored)
  tools/                  later: pos_simulator.py
  docs/                   project documents
  .github/workflows/ci.yml
```

The parent folder is `core/`, not `platform/`. See [decisions/0008-core-folder-name.md](decisions/0008-core-folder-name.md).

## How apps plug in

| Side | How |
|------|-----|
| Backend | Each app has `backend/router.py`. `core/backend/main.py` includes it under `/api/v1/<app>`. |
| Frontend | Each app exports its routes from `frontend/routes.tsx`. Core mounts them in its router. |
| Aliases | `@core`, `@shared`, `@assortment`, `@stock`, `@pricing`, `@assistant` point to the matching `frontend/` folders. |

## Request flow

```
Browser (React)
   |
   | 1. POST /api/v1/auth/login {email, password}
   v
FastAPI  -->  checks password (argon2)  -->  returns access + refresh JWT
   |
   | 2. Frontend stores tokens.
   |    Every later request sends: Authorization: Bearer <access>
   v
get_current_user
   - token valid and not expired?
   - user exists and is active?
   - (from Phase 2) store active? app on? feature on? user has access?
   |
   v
App router  (/api/v1/<app>/...)
   |
   | store_id taken from the logged-in user, never from URL or body
   v
PostgreSQL (Neon)
```

## Multi-tenancy

- Every store-owned row has a `store_id`.
- The backend reads the store ID from the logged-in user.
- A super admin has no store (`store_id` is NULL).
- From Phase 2, every query is filtered by the user's store.

## Not used at the start

No Docker, no Redis, no message queue, no hosting until July 2027. See [decisions/0005-no-docker-no-redis-at-start.md](decisions/0005-no-docker-no-redis-at-start.md).
