# Progress

Purpose: what is done, what is next, and open questions. Update it at the end of every task.

## Current phase

**Phase 2 – Platform core and Data Hub (14–27 Dec 2026)**: done on 6 Dec 2026 (early).

Phase 1 – Setup: done on 6 Dec 2026.

## Phase 2 checklist

Part A – README files
- [x] Complete root `README.md` (16 sections)
- [x] Short README in `core/`, each app folder, `shared/`, `ml/`, `tools/` and `tests/`

B1 – Database
- [x] Migration `0002`: store settings, `store_features`, `user_app_access`, `user_branch_access`, `user_permissions`, `invites`, and all Data Hub tables
- [x] Migration `0003`: `products.merged_into_id`
- [x] `docs/database.md` updated

B2 – Feature registry and access
- [x] `core/backend/features.py` (4 apps, 17 features, labels and defaults)
- [x] `require_access(app_key, feature_key, branch_param)` with the fixed order (ADR 0010)
- [x] Store ID always from the logged-in user
- [x] Audit log for store, app/feature, user, access, upload and merge actions

B3 – Routes
- [x] Super Admin: stores (list, create, get, update, suspend, reactivate), first Store Admin invite, app and feature switches, audit log
- [x] Store Admin: store settings, branches, users (invite, update, deactivate, resend), user access
- [x] Auth: accept invite, forgot password, reset password
- [x] Email over SMTP, or printed in the console when SMTP is not set
- [x] Data Hub: preview, mappings, uploads, history, status, errors.csv, delete, readiness, templates, product matches (list, merge, reject), limits

B4 – Data Hub logic (`core/backend/datahub/`)
- [x] reader, mapping, normalize, validate, load, matching, service, limits
- [x] All row checks, date formats per store, thousand separators, batches in one transaction, duplicate bills skipped, products created from sales
- [x] Product matching (RapidFuzz, same category, 90+), never automatic (ADR 0011)
- [x] ADRs 0009, 0010, 0011; rules in `core/docs/README.md`

B5 – Frontend
- [x] Super Admin: stores list, create store, store detail (Settings, Apps and features, Store Admin, Audit log), audit log page
- [x] Store Admin: store settings, branches, users, user access
- [x] Auth: accept invite, forgot password, reset password
- [x] Data: 4-step upload wizard, upload history (with delete), report page, readiness, product matching, template downloads
- [x] Sidebar and routes follow access; loading, empty and error states

B6 – Demo data
- [x] `tools/make_demo_data.py` (3 branches, 300 products in 12 categories, 90 days of sales, planted bad rows and name variants)

B7 – Tests
- [x] Backend: 113 tests (access matrix, multi-tenant isolation, invites and reset, every upload check, mapping, dates, duplicates, delete, matching, readiness)
- [x] Frontend: 8 Vitest tests (login, redirect, upload wizard, access guards)

## Demo data results (6 Dec 2026)

Uploaded through the API on a local PostgreSQL 16 (seed 42, sales 7 Sep – 5 Dec 2026):

| File | Rows | Loaded | Rejected | Already loaded | Time |
|------|------|--------|----------|----------------|------|
| products.csv | 300 | 300 | 0 | 0 | 0.2 s |
| sales.csv | 117,927 | 117,915 | 12 | 0 | 40 s |
| stock.csv | 900 | 900 | 0 | 0 | 0.3 s |
| sales.csv again | 117,927 | 0 | 12 | 117,915 | 9 s |

- The 12 rejected rows are the 10 planted bad rows (3 bad dates, 2 negative prices, 2 unknown branch, 1 future date, 1 zero quantity, 1 missing bill number) and the 2 duplicate lines.
- Result: 34,799 bills, 117,915 bill lines, 300 products, 900 stock rows. Database size about 35 MB.
- Product matching: 10 suggestions = the 10 planted variants; no false pairs.
- Readiness: all four apps ready.
- Live browser check: login, home, app pages, upload history, readiness, product matching (one merge), Super Admin stores and app switches all worked with no console errors.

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
| 2026-12-06 | Clean root done (ADR 0012) and app folders renamed to `*_app`. 113 backend tests, 8 frontend tests, lint and build pass; backend and frontend started and checked. |
| 2026-12-06 | Phase 2 finished: platform core (stores, branches, users, access, invites) and Data Hub. 113 backend tests and 8 frontend tests pass; CI green. Demo data numbers above. |
| 2026-12-06 | Fixed in Phase 2 Step 0 / during Phase 2: an early CI run failed because `pandas` was added to `requirements.txt` one commit after the code that needs it, and migration 0003 had an import-order lint error. Both fixed; rule now: run the full repo checks before every push. |
| 2026-12-06 | Structure change: the four apps moved from `apps/<app>/` to the repo root (`<app>/`). Imports, aliases, configs and docs updated. 17 backend tests, 2 frontend tests, lint and build pass. See ADR 0002. |
| 2026-12-06 | Phase 1 finished. Backend: 17 tests pass on a local PostgreSQL 16 (no Neon `.env` existed yet). Frontend: lint, typecheck, 2 Vitest tests and build pass. |

## Next

**Phase 3 – Assortment + webhook (28 Dec 2026 – 10 Jan 2027).**

## Open questions

| # | Question | Raised | Owner |
|---|---|---|---|
| 1 | Refresh tokens are stateless, so logout does not revoke them. Store them in the database (rotation + revoke) before deployment? | 2026-12-06 | Team |
| 2 | Tokens are in browser `localStorage`. Move to httpOnly cookies before deployment? | 2026-12-06 | Team |
| 3 | Login has no rate limit yet. Add a simple per-email limit in the database (no Redis)? | 2026-12-06 | Team |
| 4 | The CI badge in `README.md` uses the placeholder `<owner>`. Replace it with the GitHub owner of the repo (probably `Mahnoorjaved-mj`). | 2026-12-06 | Mahnoor |
| 5 | Uploads run as FastAPI background tasks. If the server restarts during processing, the upload stays in `processing`. Add a "retry" or a startup clean-up before deployment? | 2026-12-06 | Team |
| 6 | Product matching compares names only inside the same category. Check with real store data in the pilot whether cross-category duplicates happen. | 2026-12-06 | Team |
| 7 | A fresh 118,000-row sales upload takes about 40 s locally (more on Neon). Use PostgreSQL `COPY` if real stores need faster uploads? | 2026-12-06 | Team |
| 8 | Defaults: all four apps on for a new store; `assistant.daily_brief` and `assistant.whatsapp` off. Confirm this is what the team wants. | 2026-12-06 | Team |
| 9 | Tests and the demo upload ran on a local PostgreSQL 16, because no Neon `.env` exists on this PC yet. Run `pytest` once against the Neon test branch after setting it up. | 2026-12-06 | Mahnoor |
