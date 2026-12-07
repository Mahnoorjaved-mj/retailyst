# Changelog

Purpose: Record what was added or changed in each phase of Retailyst.

Add a new entry at the top at the end of each phase.

## FYP-1 setup guide (7 Dec 2026)

### Added

- `INTEGRATIONS.md` is now the one FYP-1 setup guide: a numbered checklist, every service with the same structure (steps, `.env` values, check command, common problems, free limits) and a Datasets section with links, licences and folders.
- `tools/check_llm.py` (one message and a tool call to Gemini and Groq) and `ml/eval/check_datasets.py` (which datasets are on the PC).
- `assortment_eval.py --dataset instacart|online_retail_ii|demo`; Online Retail II now lives in `ml/data/online_retail_ii/` and both Excel sheets are read.

## Phase 6 – FYP-1 readiness (finished early on 7 Dec 2026)

### Added

- Refresh tokens stored as SHA-256 in `refresh_tokens`, rotated on every use, reuse detection, real logout; login rate limit in `login_attempts` (5 per email, 30 per IP in 15 minutes); upload files kept in `upload_files` for **Retry** after a restart; stuck uploads and webhook events marked failed at startup (ADR 0018, migration 0011).
- Route access test: every API route needs a login unless it is on the public list.
- FYP-1 demo script and report material in `docs/fyp1/`, also as `docs/pdf/Retailyst-FYP1-Report.pdf`.
- `tools/screenshots.py` and 17 screenshots in `docs/screenshots/`.

### Fixed

- `setup_demo.py` resets the demo store with a database cascade delete.
- Branch comparison rows are sorted by branch code.
- Uploads of 10,000+ rows refresh the table statistics (`ANALYZE`): the first Stock run after the demo upload went from 47 minutes to 135 s.
- The home page counts every price suggestion (it stopped at 100).

## Phase 5 – Pricing, AI Assistant and home page (finished early on 7 Dec 2026)

### Added

- Pricing: margins, cost change alerts, price sensitivity (log-log OLS), price suggestions inside the owner's rules, accept / reject / CSV export, 6 screens, hourly job, AI Assistant tools, evaluation (ADR 0017, migration 0009).
- AI Assistant (web): Gemini with Groq fallback, 13 read-only tools filtered by access, 5 tool calls per question, monthly limit, chat page, 25-question evaluation set (ADR 0019, migration 0010).
- Home page: key sales numbers and today's top actions from Stock, Pricing and Assortment.
- `core/backend/sales_tools.py` (sales summary and top products for the AI Assistant).

## Phase 4 – Stock (finished early on 7 Dec 2026)

### Added

- Stock: daily series, seasonal naive, ETS and LightGBM with backtest and best model per item, reorder list with reasons, order settings, stock-out and dead stock alerts, fast and slow items, 7 screens with forecast band and export, nightly job, AI Assistant tools, evaluation (ADR 0016, migration 0008).

## Phase 3 – POS webhook and Assortment (finished early on 7 Dec 2026)

### Added

- POS webhook `POST /api/v1/ingest/sales`: HMAC-SHA256 over timestamp and body, 5-minute replay window, one key per store with **Rotate key**, raw requests saved in `webhook_events` and loaded in the background (202), duplicates answered with `200 {"duplicate": true}`, 1 MB limit, per-store rate limit in the database, retry for failed events, **Send test sale** (ADR 0013).
- POS webhook settings page (connection status, last sale, requests today, problems) and the store guide `core/docs/pos-webhook.md` with Python and JavaScript examples.
- `tools/pos_simulator.py` with `--store-key-id`, `--secret`, `--url`, `--rate`, `--count`, `--branch`, `--bad`, `--duplicate`.
- Stale flags (`store_app_state`) and APScheduler jobs: Assortment reruns every 15 minutes for stale stores; waiting webhook events are loaded every minute (ADR 0014).
- Assortment app: baskets, FP-Growth (Apriori baseline), rules, modes Strong / Medium / All and Expert, recommendations, bundles, shelf suggestions, branch comparison, seasonal view, CSV and Excel export, read-only tools for the AI Assistant, storage caps (ADR 0015).
- Assortment screens (7 tabs, branch picker, bar and line charts) and app taglines in the sidebar and headers.
- `model_runs` table and `ml/eval/assortment_eval.py` (HitRate@5, Precision@5, Recall@5, FP-Growth vs Apriori time).
- `tools/setup_demo.py` (demo store "Al-Noor Mart") and a 6-month demo data set with promotions, price and cost changes, low stock and dead stock.
- Migrations 0004–0007.

### Changed

- Unit tests run without a database; database tests are skipped with a clear reason. Test clean-up uses one `TRUNCATE`.

## Clean root (6 Dec 2026)

### Changed

- App folders renamed with an `_app` suffix: `assortment_app/`, `stock_app/`, `pricing_app/`, `assistant_app/`.
- `main.py` moved to `core/backend/main.py`; start with `uvicorn core.backend.main:app --reload`.
- `migrations/` moved to `core/migrations/`; Alembic settings moved from `alembic.ini` to `pyproject.toml`.
- Requirements moved to `requirements/base.txt` and `requirements/dev.txt`.
- Frontend config tidied: Vitest setup in `shared/frontend/test/setup.ts`, one `tsconfig.json`, Prettier settings in `package.json`, build output in `core/frontend/dist/`.
- Added `.vscode/settings.json` and ADR 0012. No behaviour change.

## Phase 2 – Platform core and Data Hub (14–27 Dec 2026, finished early on 6 Dec 2026)

### Added

- Migrations 0002 and 0003: store settings (date format, tax mode, week start, suspended at), feature switches, user app and branch access, user permissions, invites, and the Data Hub tables (products, bills, bill lines, stock levels, cost history, uploads, upload errors, column mappings, product match suggestions).
- Feature registry (`core/backend/features.py`) and `require_access(...)` with a fixed order of checks (ADR 0010).
- Super Admin API and screens: stores (create, edit, suspend, reactivate), app and feature switches, first Store Admin invite, audit log.
- Store Admin API and screens: store settings, branches, users (invite, edit, deactivate, resend invite), user access (apps, branches, three permissions).
- Invites, accept invite, forgot password and reset password with one-time hashed links; email over SMTP or printed in the console.
- Data Hub: CSV and Excel upload, mapping guess and saved mapping, row checks with reasons, background loading, duplicate bills skipped, upload report and rejected rows CSV, delete upload, readiness per app, template files.
- Product matching with RapidFuzz (same category, score 90+); merge or reject by a person only (ADR 0011).
- `tools/make_demo_data.py`: demo store with 3 branches, 300 products, about 118,000 sales rows and planted bad rows.
- Tests: access matrix, multi-tenant isolation, invites, every upload check, mapping, dates, duplicates, delete, matching. Frontend tests for the upload wizard and login redirect.
- ADRs 0009 (upload limits), 0010 (feature registry and access order), 0011 (no automatic product merge).

### Changed

- Users of a suspended store get 403 with a clear message instead of 401.
- `users.password_hash` can be empty until an invited user sets a password.
- App `/ping` routes now run the full access check.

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
