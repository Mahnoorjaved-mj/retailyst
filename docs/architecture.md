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
  core/                   parent platform
    backend/              main.py (FastAPI entry), config, database, security, deps, access, features, models, schemas, routers/
      datahub/            Data Hub: reader, mapping, normalize, validate, load, matching, service
    frontend/             Vite root: login, layout, routing, admin, settings and data pages (build goes to core/frontend/dist)
    migrations/           Alembic migrations
    scripts/              seed_super_admin.py
    docs/
  assortment_app/ stock_app/ pricing_app/ assistant_app/   one folder per child app, at the repo root
    backend/router.py     routes under /api/v1/<app key>
    frontend/routes.tsx + pages/
    docs/
  shared/
    backend/              helpers used by more than one app
    frontend/             UI components, API client, test setup
  tests/                  conftest.py, helpers.py, core/, fixtures/, test_app_ping.py
  ml/                     notebooks, evaluation (data is git-ignored)
  tools/                  make_demo_data.py; later pos_simulator.py
  docs/                   project documents
  requirements/           base.txt (runtime) and dev.txt (tests and lint)
  pyproject.toml          Ruff, pytest and Alembic ([tool.alembic]) settings
  package.json, tsconfig.json, vite.config.ts, eslint.config.js   frontend tooling
  .github/workflows/ci.yml
  .vscode/settings.json   shared editor settings
```

- Start the backend from the repo root: `uvicorn core.backend.main:app --reload`.
- App folder names end with `_app` (Python packages `assortment_app`, `stock_app`, ...). App keys and API paths stay short: `/api/v1/stock`.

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
