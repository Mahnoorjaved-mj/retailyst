# Progress

Purpose: what is done, what is next, and open questions. Update it at the end of every task.

## Current phase

**FYP-1 ready (7 Dec 2026).** Phase 6 – FYP-1 readiness: done. All FYP-1 phases finished early; the only open item is the AI Assistant evaluation, which needs a free API key (question 14).

Phase 5 – Pricing, AI Assistant and home page: done on 7 Dec 2026 (early). Phase 4 – Stock: done on 7 Dec 2026 (early). Phase 3 – POS webhook and Assortment: done on 7 Dec 2026. Phases 1 and 2: done on 6 Dec 2026.

**Rule: at the end of every phase, run `python tools/build_docs_pdf.py` and commit the updated PDFs.**

## Phase 6 checklist

- [x] 6.1 Demo script: [docs/fyp1/demo-script.md](docs/fyp1/demo-script.md)
- [x] 6.2 Demo store resets cleanly (`setup_demo.py` deletes the old store with a database cascade)
- [x] 6.3 Security: refresh token rotation and reuse detection, real logout, login rate limit, upload **Retry** after a restart, route access test (ADR 0018)
- [x] 6.5 Report material: [docs/fyp1/](docs/fyp1/) (summary, implementation, results, testing, FYP-2 plan)
- [x] 6.4 Screenshots: `tools/screenshots.py`, 17 screens in `docs/screenshots/`
- [x] 6.6 Final clean run: `setup_demo.py` in 4.4 minutes on Neon; full backend suite 257 passed; CI green. Report: [docs/reports/phase-6.md](docs/reports/phase-6.md)

## Phase 5 checklist

- [x] Pricing: margins, cost alerts, price sensitivity (log-log OLS), suggestions inside the owner's rules, accept / reject / export, 6 screens, hourly job, tools, evaluation (ADR 0017)
- [x] AI Assistant (web): Gemini + Groq fallback, 13 read-only tools filtered by access, 5-call cap, monthly limit, chat page, 25-question evaluation set (ADR 0019)
- [ ] AI Assistant evaluation with a real provider: **not run, no API key**
- [x] Home page: key numbers and today's top actions from Stock, Pricing and Assortment

Report: [docs/reports/phase-5.md](docs/reports/phase-5.md).

## Phase 4 checklist

- [x] Daily series per product and branch (refunds subtract)
- [x] Seasonal naive, ETS and LightGBM; backtest and best model per item; confidence (ADR 0016)
- [x] Reorder list with reasons, order settings (store, category, product), stock-out soon and dead stock alerts, fast and slow items
- [x] 7 screens with forecast band and export; nightly job; "Run forecast now"; storage cap
- [x] Tools for the AI Assistant; evaluation in `model_runs` and `stock_app/docs/results.md`

Report: [docs/reports/phase-4.md](docs/reports/phase-4.md).

## Phase 4 and 5 demo results (7 Dec 2026, Neon)

`setup_demo.py` from an empty Al-Noor Mart:

| Step | Result |
|------|--------|
| Uploads | products 300; sales 167,174 rows → 167,162 loaded, 12 rejected (94 s); stock 900 rows |
| Assortment | 49,019 bills, 47 rules (16 s) |
| Stock | 900 product-branch series, WAPE 51.3%; 21 items to reorder, 20 running out soon, 54 dead stock. 135 s. Right after the 167,162-row upload PostgreSQL had no fresh table statistics yet, so the first Stock query (reading the series) used a bad plan and the run took 47 minutes. Fixed: the Data Hub now runs `ANALYZE` after uploads of 10,000+ rows |
| Pricing | 273 products, 201 suggestions (9 s) |
| Evaluations | Stock: LightGBM WAPE 19.1% lower than seasonal naive (target 10%). Pricing: 0 rule violations in 10,323 suggestions; change error 5.09 points vs 15.30 for "no change". AI Assistant: not run (no key) |

## Phase 3 checklist

Part A – POS webhook
- [x] `POST /api/v1/ingest/sales`, key ID header, signed timestamp (5 minutes), constant-time compare
- [x] One key per store, shown once, **Rotate key**; secret derived, never stored (ADR 0013)
- [x] Same checks and loading code as file uploads (`validate_sales`, `insert_bills`)
- [x] Duplicate bills saved once; repeated request → `200 {"duplicate": true}`
- [x] Refunds and voids (`is_refund`, negative quantity)
- [x] Saved in `webhook_events`, 202, loaded in the background; failed events keep the error and can be retried
- [x] 1 MB limit; 120 requests per store per minute (database, no Redis)
- [x] Settings page: connected, last sale, requests today, problems, **Send test sale**
- [x] `tools/pos_simulator.py` with all options; `tools/README.md`
- [x] Store guide `core/docs/pos-webhook.md` (Python and JavaScript), linked from README and INTEGRATIONS
- [x] Tests: signature, old timestamp, unknown key, rotated key, duplicate, refund, bad rows, body too large, rate limit, background load, retry, isolation

Part B – Reruns
- [x] `store_app_state` stale flags from uploads and the webhook (ADR 0014)
- [x] APScheduler in the API: Assortment every 15 minutes for stale stores; one run at a time; "Run analysis now"
- [x] Runs saved in `assoc_runs`

Part C – Assortment
- [x] C1 old dashboard: **not available** (placeholder not replaced) → built from scratch
- [x] C2 tables `assoc_runs`, `assoc_rules`, `assoc_itemsets`, `model_runs`; caps 5,000 rules, 1,000 item sets, last 3 runs (ADR 0015)
- [x] C3 baskets, FP-Growth + Apriori, rules, modes, recommendations, bundles, shelf, branch comparison, seasonal, `tools.py`
- [x] C4 API with feature checks and CSV / Excel export
- [x] C5 screens (7 tabs, branch picker, charts, all states, tabs hidden when a feature is off)
- [x] C6 taglines for all four apps
- [x] C7 evaluation saved in `model_runs` and `results.md`
- [x] C8 tests (mining on hand-made data, modes, not enough data, refunds, feature off, isolation, stale + job, caps, Vitest)

## Phase 3 demo results (7 Dec 2026, Neon)

| Step | Result |
|------|--------|
| Demo data (6 months, seed 42) | 167,174 sales rows → 167,162 loaded, 12 rejected; 49,265 bills; 300 products; 900 stock rows |
| First Assortment run | 49,019 bills, 112 products, **47 rules**, 2.0 s |
| POS simulator (60 bills, 1 per second) | 60 accepted (202), 3 duplicates (200), 2 bad bills rejected with reasons; status "Connected", 63 requests today |
| Rerun after new sales | 49,077 bills (+58), 47 rules, 1.3 s; stale flag on before, off after |
| Evaluation | HitRate@5 0.228 (FP-Growth rules) vs 0.170 (most popular), **+34%**; with popular fill-in 0.263; FP-Growth 1.38 s vs Apriori 5.91 s |

Report: [docs/reports/phase-3.md](docs/reports/phase-3.md).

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
| 2026-12-07 | Phases 4 and 5 finished early: Stock (forecasts, reorder list, alerts), Pricing (margins, cost alerts, suggestions), AI Assistant (web, tool calling), home page. Phase 6 security fixes (ADR 0018), demo script and `docs/fyp1/`. Neon main database at migration 0011. |
| 2026-12-07 | Phase 3 finished: POS webhook (queue, rotate, retry, status page, simulator, guide), stale flags and scheduler, Assortment app with 7 screens, evaluation (+34% HitRate@5 over the baseline). Neon set up: databases `retailyst` and `retailyst_test` (empty default `neondb` removed). |
| 2026-12-06 | Clean root done (ADR 0012) and app folders renamed to `*_app`. 113 backend tests, 8 frontend tests, lint and build pass; backend and frontend started and checked. |
| 2026-12-06 | Phase 2 finished: platform core (stores, branches, users, access, invites) and Data Hub. 113 backend tests and 8 frontend tests pass; CI green. Demo data numbers above. |
| 2026-12-06 | Fixed in Phase 2 Step 0 / during Phase 2: an early CI run failed because `pandas` was added to `requirements.txt` one commit after the code that needs it, and migration 0003 had an import-order lint error. Both fixed; rule now: run the full repo checks before every push. |
| 2026-12-06 | Structure change: the four apps moved from `apps/<app>/` to the repo root (`<app>/`). Imports, aliases, configs and docs updated. 17 backend tests, 2 frontend tests, lint and build pass. See ADR 0002. |
| 2026-12-06 | Phase 1 finished. Backend: 17 tests pass on a local PostgreSQL 16 (no Neon `.env` existed yet). Frontend: lint, typecheck, 2 Vitest tests and build pass. |

## Next

FYP-1 is ready. Before the evaluation: add a free Gemini or Groq key and run `python ml/eval/assistant_eval.py` (question 14). Then FYP-2 ([docs/fyp1/fyp2-plan.md](docs/fyp1/fyp2-plan.md)).

## Open questions

| # | Question | Raised | Owner |
|---|---|---|---|
| 1 | Done in Phase 6 (see ADR 0018): refresh tokens are stored in the database (`refresh_tokens`) with rotation and reuse detection; logout, deactivation and password reset revoke them. | 2026-12-06 | Team |
| 2 | Done in Phase 6 (see ADR 0018): keep `localStorage` for FYP-1 (short access tokens, rotation, reuse detection); httpOnly cookie + CSRF planned for FYP-2 / deployment. | 2026-12-06 | Team |
| 3 | Done in Phase 6 (see ADR 0018): login limit in the database (`login_attempts`), 5 failed per email and 30 per IP in 15 minutes → 429. Real IP behind a proxy: FYP-2. | 2026-12-06 | Team |
| 4 | Done: the CI badge uses `Mahnoorjaved-mj` (from `git remote -v`). | 2026-12-06 | Mahnoor |
| 5 | Done in Phase 6 (see ADR 0018): at startup, stuck uploads and webhook events become `failed`; the upload file is kept in `upload_files` (max 7 days) and **Retry** processes it again. | 2026-12-06 | Team |
| 6 | Product matching compares names only inside the same category. Check with real store data in the pilot whether cross-category duplicates happen. | 2026-12-06 | Team |
| 7 | A fresh 118,000-row sales upload takes about 40 s locally (more on Neon). Use PostgreSQL `COPY` if real stores need faster uploads? | 2026-12-06 | Team |
| 8 | Defaults: all four apps on for a new store; `assistant.daily_brief` and `assistant.whatsapp` off. Confirm this is what the team wants. | 2026-12-06 | Team |
| 9 | Done: `.env` now points to Neon (`retailyst`, `retailyst_test`); tests and the demo ran on Neon. | 2026-12-06 | Mahnoor |
| 10 | The old Assortment dashboard path was never given, so Assortment was built from scratch. Share it if parts should still be compared or reused. | 2026-12-07 | Team |
| 11 | Webhook signature signs `timestamp.body` (not only the body) and secrets are derived, not stored. Both are stronger than the first plan (ADR 0013). Confirm with the team. | 2026-12-07 | Team |
| 12 | Neon project is in us-east-2: every query from Pakistan is slow (full test suite takes a long time, simulator minute took ~6 minutes). Move to a closer region (e.g. Singapore) before the demo? | 2026-12-07 | Mahnoor |
| 13 | The scheduler runs inside the API: use one worker (ADR 0014). | 2026-12-07 | Team |
| 14 | AI Assistant needs a free `GEMINI_API_KEY` or `GROQ_API_KEY` in `.env` before the demo and the evaluation (`python ml/eval/assistant_eval.py`). Check the two default model names on the providers' pages. | 2026-12-07 | Mahnoor |
| 15 | One 18% GST rate for all products in Pricing. Do real stores need rates per category? | 2026-12-07 | Team |
| 16 | Stock and Pricing results come from synthetic demo data (optimistic). Download M5 and dunnhumby for FYP-2 (`ml/README.md`). | 2026-12-07 | Team |
