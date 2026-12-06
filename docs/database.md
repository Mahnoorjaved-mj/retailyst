# Database

Purpose: Describe every table, column and migration in the Retailyst PostgreSQL database.

**Update this file with every migration, in the same pull request.**

## Basics

- PostgreSQL on Neon. See [INTEGRATIONS.md](../INTEGRATIONS.md#neon-postgresql).
- Primary keys are UUIDs unless noted.
- Times are `timestamptz` and default to the time the row was created.
- Models live in `core/backend/models.py`. Migrations live in `migrations/versions/`.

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
| password_hash | varchar(255) | Argon2 hash |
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

Primary key: (`store_id`, `app_key`).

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

## Migrations

| Migration | Phase | What it does |
|-----------|-------|--------------|
| 0001_core_tables | Phase 1 | Core tables: stores, branches, users, store_apps, audit_log |

File: `migrations/versions/0001_core_tables.py`.

## Commands

```powershell
alembic upgrade head                      # apply all migrations
alembic downgrade -1                      # undo the last migration
alembic revision -m "short description"   # create a new migration file
```

## Planned tables

Products, sales, feature switches, user access and Data Hub tables: To be decided in Phase 2.
