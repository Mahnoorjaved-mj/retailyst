# Progress

Purpose: what is done, what is next, and open questions. Update it at the end of every task.

## Current phase

**Phase 1 – Setup (6–13 Dec 2026)**: done on 6 Dec 2026.

## Phase 1 checklist

- [x] Project structure: `core/`, `assortment/`, `stock/`, `pricing/`, `assistant/`, `shared/`, `tests/`, `ml/`, `tools/`, `docs/`
- [x] Root files: `.gitignore`, `.gitattributes`, `.env.example`, `requirements*.txt`, `pyproject.toml`
- [x] FastAPI skeleton (`main.py`) and `GET /api/v1/health`
- [x] Settings from `.env` (`core/backend/config.py`)
- [x] Database engine for Neon with `pool_pre_ping` (`core/backend/database.py`)
- [x] Core models and first Alembic migration (`0001_core_tables`)
- [x] Login, refresh and `/auth/me` with JWT; argon2 password hashing
- [x] Audit log row on every login (success and failure)
- [x] `core/scripts/seed_super_admin.py`
- [x] Placeholder `GET /api/v1/<app>/ping` for the four apps (login required)
- [x] React + Vite + Tailwind frontend with aliases per app
- [x] Login page, token storage, auto refresh, logout
- [x] Protected layout: sidebar (4 apps + Admin) and top bar
- [x] Placeholder page per app, from the app's own folder
- [x] Shared UI components in `shared/frontend`
- [x] Backend tests (17) and frontend tests (2)
- [x] GitHub Actions CI: Ruff, pytest with Postgres 16, ESLint, Prettier, Vitest, build
- [x] Docs system: `docs/`, ADRs 0001–0008, five docs per app, `INTEGRATIONS.md`, `CHANGELOG.md`

## Done

| Date | Note |
|---|---|
| 2026-12-06 | Structure change: the four apps moved from `apps/<app>/` to the repo root (`<app>/`). Imports, aliases, configs and docs updated. 17 backend tests, 2 frontend tests, lint and build pass. See ADR 0002. |
| 2026-12-06 | Phase 1 finished. Backend: 17 tests pass on a local PostgreSQL 16 (no Neon `.env` existed yet). Frontend: lint, typecheck, 2 Vitest tests and build pass. |

## Next

**Phase 2 – Platform core and Data Hub (14–27 Dec 2026).**

## Open questions

| # | Question | Raised | Owner |
|---|---|---|---|
| 1 | Refresh tokens are stateless, so logout does not revoke them. Store them in the database (rotation + revoke) before deployment? | 2026-12-06 | Team |
| 2 | Tokens are in browser `localStorage`. Move to httpOnly cookies before deployment? | 2026-12-06 | Team |
| 3 | Login has no rate limit yet. Add a simple per-email limit in the database (no Redis)? | 2026-12-06 | Team |
| 4 | The CI badge in `README.md` uses the placeholder `<owner>`. Replace it with the GitHub owner of the repo (probably `Mahnoorjaved-mj`). | 2026-12-06 | Mahnoor |
