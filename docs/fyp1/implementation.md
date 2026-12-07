# Implementation

Purpose: how Retailyst is built for FYP-1: the architecture, the parent platform, each app's pipeline and methods, the AI Assistant, the database and the main design decisions with links to the ADRs.

## 1. Architecture

Retailyst is a **modular monolith** ([ADR 0001](../decisions/0001-modular-monolith.md)):

- One backend: FastAPI. Entry file `core/backend/main.py`.
- One frontend: React + Vite. Vite root `core/frontend`.
- One database: PostgreSQL on Neon ([ADR 0003](../decisions/0003-neon-postgres.md)).
- Code is split by app, not by layer ([ADR 0002](../decisions/0002-folders-by-app.md)). The parent platform is `core/` ([ADR 0008](../decisions/0008-core-folder-name.md)); the four apps are `assortment_app/`, `stock_app/`, `pricing_app/` and `assistant_app/` ([ADR 0012](../decisions/0012-clean-root.md)).
- No Docker, no Redis and no message queue ([ADR 0005](../decisions/0005-no-docker-no-redis-at-start.md)). Background work runs inside the API process.

```
Browser (React, Vite)
   |  Authorization: Bearer <access token>
   v
FastAPI (core/backend/main.py)
   |-- core routers:  /api/v1/auth, /admin, /store, /data, /home, /ingest, /health
   |-- app routers:   /api/v1/assortment, /stock, /pricing, /assistant
   |-- APScheduler:   reruns and clean-up jobs (inside the same process)
   v
PostgreSQL (Neon)
```

### How apps plug in

Source: `docs/architecture.md`.

| Side     | How                                                                                                                |
| -------- | ------------------------------------------------------------------------------------------------------------------ |
| Backend  | Each app has `backend/router.py`. `core/backend/main.py` includes it under `/api/v1/<app>`.                        |
| Frontend | Each app exports its routes from `frontend/routes.tsx`. Core mounts them in its router.                            |
| Aliases  | `@core`, `@shared`, `@assortment`, `@stock`, `@pricing`, `@assistant` point to the matching `frontend/` folders.   |
| Jobs     | Each app can list jobs in `backend/jobs.py`; the core scheduler registers them (`core/backend/jobs/scheduler.py`). |
| Tools    | Each app has read-only tools in `backend/tools.py`, used by the AI Assistant and the home page.                    |

Apps do not import from each other. Shared code lives in `shared/` or `core/` (ADR 0001).

## 2. Login and multi-tenant access

### Login

Source: `core/docs/README.md`, ADR 0018.

- Passwords are hashed with argon2.
- Login returns a short JWT access token (15 minutes) and a refresh token (7 days).
- The refresh token is a random string (`rt_` + 48 random bytes). Only its SHA-256 is stored, in `refresh_tokens`. Every refresh gives a new pair (rotation). A used token sent again more than 10 seconds later revokes the whole login (reuse detection). Logout, deactivation and password reset revoke tokens ([ADR 0018](../decisions/0018-token-storage.md)).
- Login limit: 5 failed logins per email and 30 per IP in 15 minutes, then 429. Counted in `login_attempts` (no Redis).
- Tokens stay in `localStorage` for FYP-1. httpOnly cookies with CSRF are planned for deployment.

### Access order

One feature registry (`core/backend/features.py`: 4 apps and 17 features, `PROGRESS.md`) and one dependency, `require_access(app_key, feature_key, branch_param)`. The first "no" stops the request with **403** and a clear message ([ADR 0010](../decisions/0010-feature-registry-and-access-order.md)):

| Step | Check                       | Example message                                |
| ---- | --------------------------- | ---------------------------------------------- |
| 1    | Store is active             | "Your store is suspended."                     |
| 2    | App is on for the store     | "The Stock app is turned off for your store."  |
| 3    | Feature is on for the store | "The feature 'Demand forecast' is turned off." |
| 4    | User has the app            | "You do not have access to the Stock app."     |
| 5    | User has the branch         | "You do not have access to this branch."       |

- Super Admin skips all checks (no store). Store Admin skips steps 4 and 5. Staff need rows in `user_app_access` and `user_branch_access`.
- **The store ID always comes from the logged-in user**, never from the URL or body. `tests/test_route_access.py` checks this for every route.
- Every store-owned row has a `store_id`. Every query is filtered by the user's store.
- Important actions are written to `audit_log`.

## 3. Data Hub (file uploads)

Source: `core/docs/README.md`, ADR 0009, ADR 0011. Code: `core/backend/datahub/`.

| Step       | What happens                                                                                                                                                                                                                               |
| ---------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| 1. Choose  | Kind (**sales**, **products** or **stock**) and a `.csv` or `.xlsx` file                                                                                                                                                                   |
| 2. Preview | Header and 20 rows; the column mapping is guessed from a synonym list ("Qty", "Units" → quantity)                                                                                                                                          |
| 3. Mapping | The user confirms it; it is saved per store and kind                                                                                                                                                                                       |
| 4. Checks  | Every row is checked: missing fields, unreadable or future dates (store's date format and time zone), zero quantity, negative price, unknown or forbidden branch, duplicate lines. If one line of a bill fails, the whole bill is rejected |
| 5. Load    | In the background, in batches inside one transaction. A bill that already exists (store, branch, bill number) is skipped with `ON CONFLICT DO NOTHING`                                                                                     |
| 6. Report  | Rows in file, loaded, rejected, already loaded; rejected rows as CSV with the reason                                                                                                                                                       |
| 7. Match   | Product names in the same category are compared with RapidFuzz `token_sort_ratio`; pairs with 90+ become suggestions. **Never merged automatically**: a person merges or rejects                                                           |

Limits ([ADR 0009](../decisions/0009-upload-limits.md)): 20 MB, 200,000 rows per file, 20,000 rejected rows kept, batches of 2,000 rows (5,000 for bill lines). Big tables use `bigint` keys to save space on the Neon free plan.

Since Phase 6, the uploaded file is kept in `upload_files` until the upload is done (at most 7 days). After a server restart, unfinished uploads become `failed` and can be retried (ADR 0018).

A **readiness** page shows what each app still needs (for example Stock needs sales and stock levels).

## 4. POS webhook

Source: `core/docs/pos-webhook.md`, [ADR 0013](../decisions/0013-pos-webhook-hmac.md).

| Topic      | Choice                                                                                                        |
| ---------- | ------------------------------------------------------------------------------------------------------------- |
| Endpoint   | `POST /api/v1/ingest/sales`, JSON `{"bills": [...]}`, 1–500 bills, at most 1 MB                               |
| Key        | One active key per store, made on **Settings > POS webhook**; **Rotate key** stops the old one at once        |
| Secret     | `HMAC-SHA256(WEBHOOK_SIGNING_SECRET, key_id)`; derived, never stored, shown once                              |
| Signature  | `X-Retailyst-Signature: sha256=` + HMAC-SHA256(secret, `"<timestamp>.<raw body>"`), compared in constant time |
| Replay     | The timestamp must be within 5 minutes, and it is inside the signature                                        |
| Fast reply | Save the raw request in `webhook_events`, reply **202**, load in the background                               |
| Duplicates | Every bill already saved: **200** `{"duplicate": true}`; the bills unique key saves each bill once            |
| Checks     | The same Data Hub code as file uploads (`validate_sales`, `insert_bills`)                                     |
| Limits     | 120 requests per store per minute, counted in `webhook_events` (no Redis); 429 with `Retry-After: 60`         |
| Failures   | A failed event keeps its error and can be retried; the scheduler loads events still waiting after 1 minute    |

`tools/pos_simulator.py` sends signed bills, duplicates and bad bills for tests and the demo.

## 5. Stale flags and the scheduler

Source: [ADR 0014](../decisions/0014-stale-flag-and-scheduler.md), `core/backend/jobs/scheduler.py`, each app's `backend/jobs.py`.

- A sales upload or the webhook calls `mark_stale()`. The store's sales-based apps (`assortment`, `stock`, `pricing`; `SALES_APPS` in `core/backend/app_state.py`) are marked stale in `store_app_state`.
- APScheduler (`BackgroundScheduler`) starts with the API and is off when `ENV=test`.

| Job                     | When                               | What                                                                                         |
| ----------------------- | ---------------------------------- | -------------------------------------------------------------------------------------------- |
| Assortment rerun        | Every 15 minutes                   | One run for each active, stale store with the app on                                         |
| Webhook safety net      | Every minute                       | Loads POS events that are still waiting                                                      |
| Security clean-up       | Every hour                         | Deletes old refresh tokens, login attempts and kept upload files (ADR 0018)                  |
| Stock nightly forecasts | 21:00 UTC (about 2 am in Pakistan) | Forecast for stale stores with Stock on ([ADR 0016](../decisions/0016-stock-forecasting.md)) |
| Pricing rerun           | Every hour                         | Pricing run for stale stores; cost alerts for all stores with the app on                     |

- One run at a time per store (409 "already running"). Users can also start a run by hand (**Run analysis now**, **Run forecast now**, **Run pricing now**).
- A run marks the app fresh only if no new sales came in after it started.
- **Run the API with one worker**: with more workers, each would run the jobs (ADR 0014).

## 6. Assortment pipeline

Source: `assortment_app/docs/README.md`, `docs/algorithms.md`, [ADR 0015](../decisions/0015-assortment-storage-caps.md).

1. **Baskets:** one basket per bill. Refund bills and lines with quantity 0 or less are left out. Period: last 30, 90 or 365 days (back from the last day with sales) or custom; one branch or all.
2. **Mining:** products below the minimum support are dropped; the baskets become a sparse one-hot table; **FP-Growth** (mlxtend) finds item sets of up to 3 products. **Apriori** is the baseline in the evaluation.
3. **Rules:** support, confidence, lift and bills count, computed by our own small function; ranked by lift, then confidence.
   - support = bills with A and B ÷ all bills; confidence = support(A,B) ÷ support(A); lift = confidence ÷ support(B).
4. **Modes:** one run mines at the "All" thresholds; Strong and Medium are filters when reading. Expert mode starts its own run.

| Mode   | Min support | Min confidence | Min lift |
| ------ | ----------- | -------------- | -------- |
| Strong | 2%          | 50%            | 1.5      |
| Medium | 1%          | 30%            | 1.2      |
| All    | 0.5%        | 20%            | 1.0      |

5. **Outputs:** bought together, recommendations (top 5), bundles (2–3 products), shelf suggestions (different categories, lift ≥ 1.2), branch comparison and seasonal view (computed at read time).
6. **Caps:** at most 5,000 rules and 1,000 item sets per run; last 3 runs per store and branch. Fewer than 500 bills: "not enough data".

## 7. Stock pipeline

Source: `stock_app/docs/README.md`, [ADR 0016](../decisions/0016-stock-forecasting.md).

1. **Daily series** per product and branch, in the store's time zone. Refunds subtract; missing days are 0; the last 365 days.
2. **Three models:**
   - Seasonal naive: same weekday last week.
   - ETS: Holt-Winters (statsmodels), additive weekly season, no trend; only with 4+ weeks since the first sale.
   - LightGBM: one global model for all products and branches. Features: lags 7, 14 and 28; 7 and 28-day averages; day of week, day of month, month; price and a promotion flag; category and branch. Tweedie objective, 150 trees, 31 leaves, 2 threads, at most 400,000 training rows. Recursive day-by-day forecast for 30 days.
3. **Model choice:** hide the last 4 weeks, forecast them with all three models, keep per product and branch the model with the lowest WAPE (ties: the simpler model).
4. **Band:** LightGBM quantile models (0.1 and 0.9); for the baselines, forecast ± 1.28 × spread of their backtest errors.
5. **Confidence:** less than 8 weeks of history = "low confidence"; less than 4 weeks of store data = "not enough data".
6. **Reorder:** quantity = forecast during delivery + safety stock − stock on hand, never below 0, rounded up. Safety stock = safety days × average daily forecast. Worked example: 60 a day, delivery 3 days, safety 2 days (120), stock 120 → **180**.
7. **Alerts:** running out soon = days of cover < delivery days. Dead stock = stock > 0 and no sale for 60 days, with money stuck = stock × cost.
8. **Fast and slow:** units per day in the last 28 days; top 20% fast, bottom 30% slow.
9. **Order settings:** product > category > store > defaults (delivery 3 days, safety 2 days). Only a Store Admin can change them.
10. **Storage:** only the latest run's forecasts and reorder items, plus the last 3 runs.

## 8. Pricing pipeline

Source: `pricing_app/docs/README.md`, [ADR 0017](../decisions/0017-pricing-suggestions.md).

1. **Tax:** when prices include tax, net price = price ÷ 1.18 (one 18% GST rate).
2. **Margins** on read (last 90 days): margin % = (net sales − units × cost) ÷ net sales.
3. **Cost alerts:** a cost rise of 0.5% or more; price to keep the margin = price now × new cost ÷ old cost.
4. **Elasticity:** one point per product and week (up to 104 weeks). OLS (statsmodels) of log(units) on log(price), plus a promo flag, plus month dummies only with 56+ weeks. Needs 8+ weeks and 4+ different prices; otherwise the category median ("Category average").
5. **Suggested price:** elastic (b < −1): cost × b ÷ (1 + b) on net prices; inelastic (−1 ≤ b < 0): +3%; b ≥ 0: none.
6. **Owner rules in a fixed order:** max change, minimum margin, max price per product, rounding. If no price meets every rule: no suggestion ("rule conflict"). Checks run in whole paisa.
7. **Expected effect:** new units = units × (new price ÷ old price)^b.
8. **Decision and export:** the owner (or staff with "can approve") accepts or rejects. Accepted prices export to CSV or Excel (SKU, product, old price, new price). **No code writes to a POS.**

## 9. AI Assistant: tool calling

Source: `assistant_app/docs/README.md`, [ADR 0006](../decisions/0006-gemini-and-groq-free-llms.md), [ADR 0019](../decisions/0019-ai-assistant-tool-calling.md).

```
question -> LLM -> tool calls -> our tools (access checked) -> small JSON -> LLM -> answer
```

1. The backend builds the tool list for this user: only tools of apps and features that are on and that the user can open.
2. The question, a short system prompt (store, date, currency, the user's branches, the rules) and the tools go to the LLM: Gemini first, Groq as fallback.
3. The LLM asks for tools, for example `sales_summary(period="last_7_days", branch="BR01")`.
4. Our code turns names into IDs (products with RapidFuzz WRatio 90+ and clearly ahead; branches by code or name), checks access again inside the tool (store, app, feature, branch) and runs it.
5. Results go back as small JSON: rounded, at most 15 rows, no IDs.
6. At most 5 tool calls per question; then the LLM must answer.
7. The answer is shown with a **Data used** note and saved in `assistant_messages`.

**13 read-only tools:**

| App        | Tools                                                                   |
| ---------- | ----------------------------------------------------------------------- |
| Core       | `sales_summary`, `top_products`                                         |
| Assortment | `bought_together`, `top_pairs`, `top_bundles`                           |
| Stock      | `product_forecast`, `reorder_list`, `stock_out_soon`, `dead_stock`      |
| Pricing    | `margins`, `low_margin_products`, `price_suggestions`, `cost_increases` |

Rules and limits:

- The model never writes SQL and never sees tables. Every number comes from a tool result.
- "I don't have that data" when a tool returns nothing. Answers in the user's language (Urdu or English).
- Fallback once to the other provider on 429, timeout or 5xx. Both fail or no key: a clear message (503), never a crash.
- Plain REST with `httpx`, no SDKs. Default models `gemini-2.5-flash` and `llama-3.3-70b-versatile`.
- Monthly limit per store: 300 answered questions by default (`ASSISTANT_MONTHLY_QUESTIONS`); over the limit → 429.

## 10. Home page

`core/backend/routers/home.py` shows key sales numbers and today's top actions from all apps. Actions come from each app's read-only tools, so the same access rules apply: an app or feature the user cannot open is left out.

## 11. Database

Source: [docs/database.md](../database.md). Models: `core/backend/models.py`, `core/backend/datahub/models.py` and each app's `backend/models.py`. Migrations: `core/migrations/versions/`.

### Table groups

| Group               | Tables                                                                                                                                        | Phase |
| ------------------- | --------------------------------------------------------------------------------------------------------------------------------------------- | ----- |
| Core                | `stores`, `branches`, `users`, `store_apps`, `audit_log`                                                                                      | 1     |
| Platform and access | `store_features`, `user_app_access`, `user_branch_access`, `user_permissions`, `invites`                                                      | 2     |
| Data Hub            | `uploads`, `products`, `bills`, `bill_lines`, `stock_levels`, `cost_history`, `upload_errors`, `column_mappings`, `product_match_suggestions` | 2     |
| Webhook and reruns  | `webhook_keys`, `webhook_events`, `store_app_state`                                                                                           | 3     |
| Evaluation          | `model_runs` (every evaluation or training result, for all apps)                                                                              | 3     |
| Assortment          | `assoc_runs`, `assoc_rules`, `assoc_itemsets`                                                                                                 | 3     |
| Stock               | `order_settings`, `forecast_runs`, `forecasts`, `reorder_items`, `stock_alerts`                                                               | 4     |
| Pricing             | `price_rules`, `price_rule_max_prices`, `pricing_runs`, `elasticity`, `price_suggestions`, `cost_change_alerts`                               | 5     |
| AI Assistant        | `assistant_messages`, `assistant_settings`                                                                                                    | 5     |
| Security            | `refresh_tokens`, `login_attempts`, `upload_files`                                                                                            | 6     |

Main rules:

- Primary keys are UUIDs; big tables use `bigint` keys (ADR 0009).
- Every store-owned table has `store_id` with cascade delete.
- `bills` is unique on (`store_id`, `branch_id`, `bill_no`), so a bill is never loaded twice.
- Tokens and secrets are stored only as hashes (invites, refresh tokens) or not at all (webhook secrets).
- App result tables keep only the last 3 runs (and Stock only the latest forecasts) to fit the Neon free plan.

### Migrations

| Migration                        | Phase | What it does                                                                                                    |
| -------------------------------- | ----- | --------------------------------------------------------------------------------------------------------------- |
| `0001_core_tables`               | 1     | Core tables: stores, branches, users, store_apps, audit_log                                                     |
| `0002_platform_and_data_hub`     | 2     | Store settings, feature switches, user access and permissions, invites, all Data Hub tables                     |
| `0003_product_merged_into`       | 2     | `products.merged_into_id`, so merged products keep pointing to the kept product                                 |
| `0004_webhook_keys`              | 3     | `webhook_keys`                                                                                                  |
| `0005_webhook_events`            | 3     | `webhook_events` (POS request queue)                                                                            |
| `0006_store_app_state`           | 3     | `store_app_state` (stale flags)                                                                                 |
| `0007_assortment_and_model_runs` | 3     | `model_runs`, `assoc_runs`, `assoc_rules`, `assoc_itemsets`                                                     |
| `0008_stock`                     | 4     | `order_settings`, `forecast_runs`, `forecasts`, `reorder_items`, `stock_alerts`                                 |
| `0009_pricing`                   | 5     | `price_rules`, `price_rule_max_prices`, `pricing_runs`, `elasticity`, `price_suggestions`, `cost_change_alerts` |
| `0010_assistant`                 | 5     | `assistant_messages`, `assistant_settings`                                                                      |
| `0011_security`                  | 6     | `refresh_tokens`, `login_attempts`, `upload_files`                                                              |

```powershell
alembic upgrade head      # apply all migrations
alembic downgrade -1      # undo the last migration
```

## 12. Main design decisions

All ADRs: [docs/decisions/README.md](../decisions/README.md).

| ADR                                                            | Decision                                                              | Main reason                                                              |
| -------------------------------------------------------------- | --------------------------------------------------------------------- | ------------------------------------------------------------------------ |
| [0001](../decisions/0001-modular-monolith.md)                  | Modular monolith                                                      | One login, one database, one deploy; simple for a small team             |
| [0002](../decisions/0002-folders-by-app.md)                    | Folders by app, apps at the repo root                                 | Clear ownership, fewer merge conflicts                                   |
| [0003](../decisions/0003-neon-postgres.md)                     | PostgreSQL on Neon                                                    | Real PostgreSQL, free, test branch in one click                          |
| [0004](../decisions/0004-free-tools-only.md)                   | Free tools only                                                       | No budget; anyone can run it                                             |
| [0005](../decisions/0005-no-docker-no-redis-at-start.md)       | No Docker and no Redis at the start                                   | Easier setup on Windows laptops                                          |
| [0006](../decisions/0006-gemini-and-groq-free-llms.md)         | Gemini main, Groq fallback                                            | Free keys with tool calling; two providers cover rate limits             |
| [0007](../decisions/0007-deploy-at-the-end.md)                 | Deploy in July 2027                                                   | More time for features; demos run on a laptop                            |
| [0008](../decisions/0008-core-folder-name.md)                  | Parent folder is `core/`                                              | `platform` clashes with a Python standard library module                 |
| [0009](../decisions/0009-upload-limits.md)                     | Upload limits, background loading, `bigint` keys                      | Neon free storage, no worker process                                     |
| [0010](../decisions/0010-feature-registry-and-access-order.md) | One feature registry, fixed access order                              | Same rule everywhere and the most useful error message                   |
| [0011](../decisions/0011-no-automatic-product-merge.md)        | No automatic product merge                                            | A wrong merge is worse than a missed duplicate                           |
| [0012](../decisions/0012-clean-root.md)                        | Clean repo root, `_app` folders                                       | The main parts are visible at a glance                                   |
| [0013](../decisions/0013-pos-webhook-hmac.md)                  | POS webhook with HMAC over timestamp and body                         | Stops changed and replayed requests; a database leak gives no secrets    |
| [0014](../decisions/0014-stale-flag-and-scheduler.md)          | Stale flags and APScheduler in the API                                | Free and simple; many sales still cause one run                          |
| [0015](../decisions/0015-assortment-storage-caps.md)           | Assortment caps; one run serves all modes                             | Neon storage; instant mode switch                                        |
| [0016](../decisions/0016-stock-forecasting.md)                 | Three models, best per item, recursive LightGBM, nightly run          | No model wins everywhere; light enough for a laptop                      |
| [0017](../decisions/0017-pricing-suggestions.md)               | Log-log elasticity, rules in a fixed order, never touch POS prices    | Owners stay in control; simple to explain                                |
| [0018](../decisions/0018-token-storage.md)                     | Refresh rotation, login limit, upload Retry; `localStorage` for FYP-1 | Real logout and short-lived stolen tokens without new services           |
| [0019](../decisions/0019-ai-assistant-tool-calling.md)         | Tool calling only, access checked in every tool, fallback and limits  | Numbers are correct and testable; a tricked model cannot read other data |

App-level choices are in each app's `docs/decisions.md`.
