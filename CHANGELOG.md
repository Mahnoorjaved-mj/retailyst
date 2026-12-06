# Changelog

Purpose: Record what was added or changed in each phase of Retailyst.

Add a new entry at the top at the end of each phase.

## Phase 1 – Setup (6–13 Dec 2026)

### Added

- Project structure: modular monolith with `core/`, one folder per app (`assortment/`, `stock/`, `pricing/`, `assistant/`), `shared/`, `tests/`, `ml/`, `tools/` and `docs/`.
- Docs system: project docs in `docs/`, decision records in `docs/decisions/`, five docs per app, `INTEGRATIONS.md` and this changelog.
- FastAPI skeleton with `main.py` and settings from `.env`.
- Health route `GET /api/v1/health` with database check (503 when the database is down).
- Core tables: stores, branches, users, store_apps, audit_log.
- First Alembic migration `0001_core_tables`.
- Login with JWT access token (15 minutes) and refresh token (7 days).
- Password hashing with argon2.
- Routes `POST /api/v1/auth/login`, `POST /api/v1/auth/refresh`, `GET /api/v1/auth/me`.
- Audit log rows on login (`auth.login`) and failed login (`auth.login_failed`).
- Seed script `python -m core.scripts.seed_super_admin` to create the first super admin.
- Placeholder app routes `GET /api/v1/<app>/ping` for assortment, stock, pricing and assistant.
- React frontend: login page, protected layout and placeholder pages for each app.
- Shared frontend parts: Button, Card, Input, Spinner, PageHeader and API client.
- Backend tests (pytest + httpx2) and frontend tests (Vitest + Testing Library).
- CI on GitHub Actions: Ruff, pytest with a postgres:16 container, ESLint, Vitest and build.

### Structure change (6 Dec 2026)

- Moved the four apps from `apps/<app>/` to the repo root: `assortment/`, `stock/`, `pricing/`, `assistant/`.
- Python imports are now `<app>.backend...`; frontend aliases point to `<app>/frontend`.
- No behaviour change.
