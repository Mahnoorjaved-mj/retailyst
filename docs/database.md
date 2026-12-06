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
| webhook_keys | id (uuid) | store_id, key_id (unique, public, `whk_...`), label, created_by, created_at, last_used_at, revoked_at | Keys a POS uses to send sales. The secret is derived from `WEBHOOK_SIGNING_SECRET` and never stored (ADR 0013) |

Bills from the webhook are saved in `bills` with `source = 'webhook'` and no `upload_id`.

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

## Migrations

| Migration | Phase | What it does |
|-----------|-------|--------------|
| 0001_core_tables | Phase 1 | Core tables: stores, branches, users, store_apps, audit_log |
| 0002_platform_and_data_hub | Phase 2 | Store settings, feature switches, user access and permissions, invites, and all Data Hub tables. `users.password_hash` becomes nullable |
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
