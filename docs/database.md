# Database

Purpose: Describe every table, column and migration in the Retailyst PostgreSQL database.

**Update this file with every migration, in the same pull request.**

## Basics

- PostgreSQL on Neon. See [INTEGRATIONS.md](../INTEGRATIONS.md#neon-postgresql).
- Primary keys are UUIDs unless noted.
- Times are `timestamptz` and default to the time the row was created.
- Models live in `core/backend/models.py`. Data Hub models live in `core/backend/datahub/models.py`. Migrations live in `core/migrations/versions/`. Alembic settings are in `pyproject.toml` (`[tool.alembic]`).

## Phase 1 tables

### stores

One row per customer store (tenant).

| Column | Type | Notes |
|--------|------|-------|
| id | uuid | Primary key |
| name | varchar(200) | Store name |
| country | varchar(2) | ISO 2-letter code, e.g. `PK` |
| currency | varchar(3) | ISO 3-letter code, e.g. `PKR` |
| timezone | varchar(64) | Default `Asia/Karachi` |
| status | varchar(20) | `active` or `suspended` (check constraint). Default `active` |
| created_at | timestamptz | |

### branches

Branches of a store.

| Column | Type | Notes |
|--------|------|-------|
| id | uuid | Primary key |
| store_id | uuid | FK to `stores.id`, cascade delete. Indexed |
| code | varchar(50) | Must match the branch code in POS files |
| name | varchar(200) | Branch name |

Unique: (`store_id`, `code`).

### users

| Column | Type | Notes |
|--------|------|-------|
| id | uuid | Primary key |
| store_id | uuid | FK to `stores.id`, cascade delete. Nullable. Indexed |
| email | varchar(320) | Unique, stored in lower case |
| full_name | varchar(200) | |
| password_hash | varchar(255) | Argon2 hash. NULL until an invited user sets a password (Phase 2) |
| role | varchar(20) | `super_admin`, `store_admin` or `staff` (check constraint) |
| is_active | boolean | Default `true` |
| created_at | timestamptz | |

Check constraint: `store_id` is NULL if and only if `role = 'super_admin'`.

### store_apps

Which child apps are turned on for each store.

| Column | Type | Notes |
|--------|------|-------|
| store_id | uuid | FK to `stores.id`, cascade delete. Part of primary key |
| app_key | varchar(30) | `assortment`, `stock`, `pricing` or `assistant` (check constraint). Part of primary key |
| enabled | boolean | Default `false` |

Primary key: (`store_id`, `app_key`). No row = use the default from `core/backend/features.py`.

### audit_log

Record of important actions.

| Column | Type | Notes |
|--------|------|-------|
| id | uuid | Primary key |
| store_id | uuid | FK to `stores.id`. Nullable. Set NULL when the store is deleted |
| user_id | uuid | FK to `users.id`. Nullable. Set NULL when the user is deleted |
| action | varchar(100) | e.g. `auth.login`, `auth.login_failed` |
| details | jsonb | Extra data about the action |
| created_at | timestamptz | |

Index: (`store_id`, `created_at`).

### stores – columns added in Phase 2

| Column | Type | Notes |
|--------|------|-------|
| date_format | varchar(20) | How dates are written in this store's files: `DD/MM/YYYY` (default), `MM/DD/YYYY`, `YYYY-MM-DD`, `DD-MM-YYYY`, `DD.MM.YYYY` |
| tax_mode | varchar(10) | `inclusive` (default) or `exclusive` – are POS prices with tax |
| week_start | varchar(9) | `monday` (default) … `sunday` – used by weekly reports |
| suspended_at | timestamptz | Set when a Super Admin suspends the store |

## Phase 2 tables – platform

| Table | Key | Columns | Purpose |
|-------|-----|---------|---------|
| store_features | (store_id, feature_key) | enabled | Feature switches per store. No row = default from `features.py` |
| user_app_access | (user_id, app_key) | – | Apps a **staff** user may open. Store admins open all apps |
| user_branch_access | (user_id, branch_id) | – | Branches a **staff** user may see. Store admins see all branches |
| user_permissions | user_id | can_upload, can_use_whatsapp, can_approve (all default false) | Extra rights of a staff user. Store admins have all |
| invites | id (uuid) | user_id, kind (`invite` or `password_reset`), token_hash (SHA-256, unique), expires_at, used_at, created_at | One-time links. The token itself is never stored |

## Phase 3 tables

| Table | Key | Columns | Purpose |
|-------|-----|---------|---------|
| webhook_keys | id (uuid) | store_id, key_id (unique, public, `whk_...`), label, created_by, created_at, last_used_at, revoked_at | POS webhook keys. One active key per store. The secret is derived from `WEBHOOK_SIGNING_SECRET` and never stored (ADR 0013) |
| webhook_events | id (uuid) | store_id, key_id, received_at, payload (jsonb, the request as sent), bills_count, is_test, status (`queued`, `processing`, `done`, `rejected`, `failed`, `test`), attempts, accepted, duplicates, rejected (jsonb: bills with reasons), error, processed_at | Every POS request. Loaded in the background; failed ones can be retried. Indexes (store_id, received_at) and (status). Also used for the per-store rate limit |
| store_app_state | (store_id, app_key) | stale, stale_since, stale_reason (`upload` or `webhook`), last_run_at | Are an app's saved results out of date? (ADR 0014) |
| model_runs | id (uuid) | app, model, dataset, store_id (nullable), params (jsonb), metrics (jsonb), created_at | Every evaluation or training result, for all apps. Index (app, created_at) |
| assoc_runs | id (uuid) | store_id, branch_id (NULL = all), period_start, period_end, mode, min_support, min_confidence, min_lift, bills_used, items_used, rules_found, trigger (`manual` or `auto`), status (`queued`, `running`, `done`, `not_enough_data`, `failed`), started_at, finished_at, seconds, error | One Assortment analysis. Last 3 finished runs kept per store and branch (ADR 0015) |
| assoc_rules | id (bigint) | run_id, store_id, antecedent (text[] product IDs), consequent (text[]), support, confidence, lift, bills_count | Association rules. At most 5,000 per run. Index (run_id, lift) |
| assoc_itemsets | id (bigint) | run_id, store_id, product_ids (text[]), support, lift (support / product of single supports), size, bills_count | Item sets of 2–3 products (bundles). At most 1,000 per run |

Bills from the webhook are saved in `bills` with `source = 'webhook'` and no `upload_id`. Deleting a run deletes its rules and item sets (cascade).

## Phase 4 tables – Stock

| Table | Key | Columns | Purpose |
|-------|-----|---------|---------|
| order_settings | id (uuid) | store_id, level (`store`, `category`, `product`), category (nullable), product_id (nullable), delivery_days (int, 0–365), safety_days (numeric, nullable), safety_qty (numeric, nullable), updated_by, updated_at | Delivery time and safety stock. The most specific row wins (product > category > store). No row: delivery 3 days, safety 2 days of sales. Index (store_id) |
| forecast_runs | id (uuid) | store_id, model (`auto`), horizon_days (30), status (`queued`, `running`, `done`, `not_enough_data`, `failed`), trigger (`manual` or `auto`), started_at, finished_at, metrics (jsonb: backtest WAPE per model, models used, counts, seconds), error | One Stock forecast. Last 3 finished runs kept per store (ADR 0016). Index (store_id, started_at) |
| forecasts | id (bigint) | run_id, store_id, branch_id, product_id, date, value, low, high, model (`naive`, `ets`, `lightgbm`), wape (backtest WAPE of the chosen model), confidence (`normal` or `low`) | Daily forecast, 30 days ahead. Only the latest finished run's rows are kept per store. Indexes (store_id, product_id, date) and (run_id) |
| reorder_items | id (bigint) | run_id, store_id, branch_id, product_id, stock_on_hand, daily_forecast, delivery_days, forecast_during_delivery, safety_stock, reorder_qty (int), days_of_cover (NULL = no sales expected), reason | One row per product and branch with a stock count (quantity 0 included). Latest run only. Indexes (store_id, branch_id) and (run_id) |
| stock_alerts | id (uuid) | store_id, branch_id, product_id, kind (`stock_out_soon` or `dead_stock`), details (jsonb), created_at, resolved_at | Open alerts are updated by each run; alerts that no longer apply get resolved_at; resolved alerts are deleted after 30 days. Index (store_id, created_at) |

Deleting a run deletes its forecasts and reorder items (cascade). Deleting a store, branch or product deletes its Stock rows.

## Phase 2 tables – Data Hub

Every Data Hub table has `store_id` (FK to `stores`, cascade delete). Big tables use `bigint` keys to save space (ADR 0009).

### uploads

| Column | Type | Notes |
|--------|------|-------|
| id | uuid | Primary key |
| store_id, user_id | uuid | Who uploaded, for which store |
| file_name | varchar(255) | |
| kind | varchar(10) | `sales`, `products` or `stock` |
| status | varchar(12) | `pending`, `processing`, `done` or `failed` |
| rows_total, rows_ok, rows_bad, rows_skipped | int | Counts for the upload report. `rows_skipped` = already loaded before |
| message | text | Error message when `failed`, or a short note |
| mapping | jsonb | The column mapping used |
| created_at, finished_at | timestamptz | |

Index: (`store_id`, `created_at`).

### products

| Column | Type | Notes |
|--------|------|-------|
| id | uuid | Primary key |
| sku | varchar(100) | Optional. Unique per store when present (partial unique index) |
| name | varchar(300) | As written in the file |
| name_key | varchar(300) | Cleaned name (lower case, no symbols, single spaces). Used to find the product again |
| category, unit | varchar | Optional |
| cost_price | numeric(12,2) | Latest cost. History in `cost_history` |
| is_active | boolean | `false` after the product is merged into another one |
| merged_into_id | uuid | FK to `products.id`. The product it was merged into (migration 0003). New uploads that use the old SKU or name land on the kept product |
| upload_id | uuid | Upload that created it (set NULL when the upload is deleted) |
| created_at | timestamptz | |

Index: (`store_id`, `name_key`).

### bills and bill_lines

| Table | Columns | Notes |
|-------|---------|-------|
| bills | id (bigint), store_id, branch_id, bill_no, sold_at (timestamptz), total numeric(14,2), source (`upload` or `webhook`), upload_id, is_refund | **Unique (store_id, branch_id, bill_no)**: the same bill is never loaded twice. Indexes on (store_id, sold_at) and upload_id. Deleting the upload deletes its bills |
| bill_lines | id (bigint), store_id, bill_id, product_id, qty numeric(12,3), unit_price numeric(12,2), discount numeric(12,2) | Cascade delete with the bill. Indexes on bill_id and (store_id, product_id) |

### stock_levels and cost_history

| Table | Columns | Notes |
|-------|---------|-------|
| stock_levels | id (bigint), store_id, branch_id, product_id, qty, as_of (date), upload_id | Unique (store_id, branch_id, product_id, as_of). Index (store_id, as_of) |
| cost_history | id (bigint), store_id, product_id, cost, valid_from (date), upload_id | One row each time a product's cost changes. Index (store_id, valid_from) |

### upload_errors, column_mappings, product_match_suggestions

| Table | Columns | Notes |
|-------|---------|-------|
| upload_errors | id (bigint), upload_id, store_id, row_number, column, reason, raw (jsonb) | Rejected rows with the reason. Row 1 is the header. Cascade delete with the upload |
| column_mappings | (store_id, kind) primary key, mapping (jsonb), updated_at | Confirmed mapping `{our field: file column}` per store and kind |
| product_match_suggestions | id, store_id, product_a, product_b, score, status (`new`, `merged`, `rejected`), decided_by, decided_at, created_at | Possible duplicate products. Unique (product_a, product_b). Never merged automatically |

## Phase 5 tables – Pricing

All keyed by store (FK to `stores`, cascade delete). Product FKs cascade when a product is deleted.

| Table | Key | Columns | Purpose |
|-------|-----|---------|---------|
| price_rules | store_id | min_margin_pct (default 10), max_change_pct (default 10), rounding (`none`, `end_9`, `nearest_5`, `nearest_10`; default `none`), updated_by, updated_at | The owner's price rules. No row = defaults |
| price_rule_max_prices | (store_id, product_id) | max_price (> 0) | Optional max price per product |
| pricing_runs | id (uuid) | store_id, status (`queued`, `running`, `done`, `not_enough_data`, `failed`), trigger (`manual` or `auto`), started_at, finished_at, products_used, suggestions_made, rule_conflicts, error | One Pricing run. Last 3 finished runs kept per store. Index (store_id, started_at) |
| elasticity | id (bigint) | run_id (cascade), store_id, product_id, value, r2 (NULL for category averages), points (weeks), source (`own` or `category`) | Price sensitivity per product and run. Indexes (run_id, product_id), (store_id) |
| price_suggestions | id (uuid) | run_id (**NULL-able, ON DELETE SET NULL**), store_id, product_id, current_price, cost, suggested_price, elasticity, elasticity_source, reason, expected_qty_change_pct, expected_profit_change (per week, net of tax), status (`new`, `accepted`, `rejected`, `exported`), decided_by, decided_at, created_at | Suggested prices and the owner's decision. Indexes (store_id, status), (run_id) |
| cost_change_alerts | id (uuid) | store_id, product_id, old_cost, new_cost, change_pct, changed_on (valid_from of the new cost), current_price, price_to_keep_margin, created_at, resolved_at, resolved_by | A cost went up. Unique (store_id, product_id, changed_on, new_cost). Index (store_id, created_at) |

When old runs are deleted, their `new` and `rejected` suggestions are deleted first; `accepted` and `exported` suggestions stay with `run_id = NULL`, so the record of approved prices is kept. A new run deletes all `new` suggestions of the store (they are replaced). Retailyst never writes prices to a POS (ADR 0017).

## Phase 5 tables – AI Assistant

Both keyed by store (FK to `stores`, cascade delete). See [ADR 0019](decisions/0019-ai-assistant-tool-calling.md).

| Table | Key | Columns | Purpose |
|-------|-----|---------|---------|
| assistant_messages | id (uuid) | store_id, user_id (FK to `users`, SET NULL), conversation_id (groups one chat), question, answer (NULL when not answered), tools_used (jsonb: `[{name, args, ok, ms, period, branch, error}]`), provider (`gemini`, `groq`), model, tokens_in, tokens_out, duration_ms, status (`ok`, `error`, `limit`), error, created_at | One question and its answer. Only `ok` rows count for the monthly limit. Indexes (store_id, created_at) and (user_id, conversation_id) |
| assistant_settings | store_id | monthly_questions, updated_at | Optional per-store monthly question limit. No row = `ASSISTANT_MONTHLY_QUESTIONS` (default 300) |

The assistant only reads data: no tool writes to any table. Only `assistant_messages` is written, by our code.

## Phase 6 tables – security

See [ADR 0018](decisions/0018-token-storage.md).

| Table | Key | Columns | Purpose |
|-------|-----|---------|---------|
| refresh_tokens | id (uuid) | user_id (cascade), family_id (one login), token_hash (SHA-256, unique), expires_at, created_at, used_at, revoked_at, user_agent, ip | Refresh tokens. Each one works once and gives the next one in the same family. A used token sent again revokes the family. Logout revokes the family; deactivation and password reset revoke all of the user's tokens. Indexes on user_id and family_id. Rows expired over a day ago are deleted every hour |
| login_attempts | id (bigint) | email (lower case, as typed), ip, success, created_at | Every login try, for the rate limit (5 failed per email, 30 per IP in 15 minutes). Indexes (email, created_at) and (ip, created_at). Rows older than one day are deleted every hour |
| upload_files | upload_id (FK to `uploads`, cascade) | content (bytea), created_at | The uploaded file, kept so a failed upload can be retried. Deleted when the upload is done, and after 7 days (`UPLOAD_FILE_KEEP_DAYS`) |

At startup the API marks uploads still `pending` or `processing` as `failed` (their file is kept for **Retry**) and webhook events still `processing` as `failed`.

## Migrations

| Migration | Phase | What it does |
|-----------|-------|--------------|
| 0001_core_tables | Phase 1 | Core tables: stores, branches, users, store_apps, audit_log |
| 0002_platform_and_data_hub | Phase 2 | Store settings, feature switches, user access and permissions, invites, and all Data Hub tables. `users.password_hash` becomes nullable |
| 0011_security | Phase 6 | `refresh_tokens`, `login_attempts`, `upload_files` |
| 0010_assistant | Phase 5 | AI Assistant: `assistant_messages`, `assistant_settings` |
| 0009_pricing | Phase 5 | Pricing: `price_rules`, `price_rule_max_prices`, `pricing_runs`, `elasticity`, `price_suggestions`, `cost_change_alerts` |
| 0008_stock | Phase 4 | Stock: `order_settings`, `forecast_runs`, `forecasts`, `reorder_items`, `stock_alerts` |
| 0007_assortment_and_model_runs | Phase 3 | `model_runs`, `assoc_runs`, `assoc_rules`, `assoc_itemsets` |
| 0006_store_app_state | Phase 3 | `store_app_state` (stale flags) |
| 0005_webhook_events | Phase 3 | `webhook_events` (POS request queue) |
| 0004_webhook_keys | Phase 3 | `webhook_keys` table for the POS webhook |
| 0003_product_merged_into | Phase 2 | `products.merged_into_id` so merged products keep pointing to the kept product |

Files: `core/migrations/versions/`.

## Commands

```powershell
alembic upgrade head                      # apply all migrations
alembic downgrade -1                      # undo the last migration
alembic revision -m "short description"   # create a new migration file
```

## Planned tables

App result tables (for example forecasts and price suggestions): To be decided in Phases 3–5.
