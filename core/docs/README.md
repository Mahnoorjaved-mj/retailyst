# Core (Parent Platform)

Purpose: Describe the parent platform that every Retailyst app runs on.

## What it does

Core holds everything the four apps share: login, stores, branches, users, app switches, the audit log and the way data comes in (Data Hub and POS webhook).

## Who uses it

| Role | Uses core to |
|------|--------------|
| Super admin | Create and suspend stores, turn apps and features on or off, invite the first Store Admin, read the audit log. |
| Store admin | Store settings, branches, users and their access; upload data and review product matches. |
| Staff | Open the apps and branches they were given. Upload data only with the upload permission. |

## Features in FYP scope

| Feature | Phase |
|---------|-------|
| Login with access and refresh tokens | 1 |
| Core tables: stores, branches, users, store apps, audit log | 1 |
| Audit log on login | 1 |
| Health route | 1 |
| Stores, branches and users management | 2 |
| App and feature switches per store | 2 |
| User access by app and by branch | 2 |
| Data Hub: CSV/Excel upload, column mapping, data checks, product name matching, upload report | 2 |
| POS sales webhook with HMAC signature and duplicate-bill protection | 3 |
| POS simulator (`tools/pos_simulator.py`) | 3 |
| Refresh token rotation, real logout, login rate limit, upload Retry after a restart | 6 |

## How it works

1. A user logs in with email and password.
2. Core checks the password (argon2) and returns an access token and a refresh token.
3. The frontend sends the access token with every request.
4. Core checks the token and that the user is active.
5. For app routes, core checks in a fixed order: store active → app on → feature on → user has the app → user has the branch ([ADR 0010](../../docs/decisions/0010-feature-registry-and-access-order.md)).
6. The request goes to the app router. The store ID comes from the logged-in user.
7. Important actions are written to the audit log.

## Data it needs

- Phase 1: only the super admin from `.env` (created by `python -m core.scripts.seed_super_admin`).
- Phase 2: store, branch and user details; sales, products and stock files from the store's POS (see the Data Hub rules below).
- Phase 3: live sales from the POS webhook.

## Code

| Part | Location |
|------|----------|
| Backend | `core/backend/` (config, database, security, deps, access, features, invites, email, models, schemas, routers) |
| Data Hub | `core/backend/datahub/` (reader, mapping, normalize, validate, load, matching, service, limits) |
| Frontend | `core/frontend/` (login, layout, routing, admin, settings and data pages) |
| Scripts | `core/scripts/seed_super_admin.py` |
| Tests | `tests/core/` |

## Data Hub rules

### Upload flow

1. Choose the kind (**sales**, **products** or **stock**) and the file (`.csv` or `.xlsx`).
2. **Preview:** we read the header and 20 rows and guess the column mapping from a synonym list (for example "Qty", "Quantity", "Units" → quantity; "Item Desc", "Product Name" → product).
3. The user confirms the mapping. It is saved per store and kind, and offered next time.
4. The upload is processed in the background. The page polls the status.
5. **Report:** rows in file, loaded, rejected, already loaded. Rejected rows can be downloaded as CSV with the reason.

### Standard formats

| Kind | Required | Optional |
|------|----------|----------|
| Sales | branch code, bill number, date/time, product (SKU **or** name), quantity, unit price | discount, refund flag, category |
| Products | product name | SKU, category, unit, cost price |
| Stock | branch code, product (SKU or name), quantity on hand | stock date (default: today) |

### Checks (each failure = a rejected row with a reason)

| Check | Example reason |
|-------|----------------|
| Required field missing | "Bill number is missing." |
| Date cannot be read in the store's date format | "Date '32/13/2026' cannot be read as DD/MM/YYYY." |
| Date in the future (store time zone) | "Date 01/01/2099 is in the future." |
| Quantity zero | "Quantity is zero." |
| Negative quantity without refund flag | "Negative quantity is only allowed when the row is a refund." |
| Negative price or discount | "Price is negative." |
| Branch code not in this store | "Branch code 'BR99' is not set up for this store." |
| Branch the user may not use | "You do not have access to branch 'BR02'." |
| Number cannot be read | "Quantity 'abc' is not a number." |
| Duplicate line in the same file | "Duplicate line: same as row 102." |
| Another line of the same bill failed | "Another line of this bill was rejected (row 12)." (no half bills) |

- Dates follow the store's `date_format` (05/10/2026 = 5 October for a Pakistan store). ISO dates (`2026-10-05`) always work. Times are read in the store's time zone.
- Numbers may have thousand separators and currency text ("1,250.00", "Rs 1,250").
- Files may be UTF-8 (with or without BOM) or Windows-1252; CSV separators `,` `;` tab or `|`.

### Loading

- In batches inside one transaction: the whole file is loaded or nothing is.
- A bill that already exists (same store, branch, bill number) is skipped and counted as **already loaded**. The database unique key makes this safe even for two uploads at once.
- Products are found by SKU, then by cleaned name. New products are created from sales and stock rows.
- Products file: a cost change adds a row to `cost_history`. Unchanged rows count as already loaded.
- **Delete upload** removes the bills, stock rows and cost rows from that file, and the products it created if nothing else uses them. Changes to category or unit made by a products file are not undone.

### Product matching

- After each upload, names are compared inside the same category with RapidFuzz `token_sort_ratio`. Pairs scoring **90 or more** are suggested.
- **Never merged automatically** ([ADR 0011](../../docs/decisions/0011-no-automatic-product-merge.md)). A user merges or rejects each pair.

### Limits ([ADR 0009](../../docs/decisions/0009-upload-limits.md))

| Limit | Value |
|-------|-------|
| File size | 20 MB |
| Rows per file | 200,000 |
| Rejected rows kept | 20,000 per upload |
| Match threshold | 90 / 100 |

### Readiness

| App | Needs |
|-----|-------|
| Assortment | Sales, with at least one bill that has 2+ products |
| Stock | Sales and stock levels |
| Pricing | Sales and products with cost prices |
| AI Assistant | At least one other app ready |

## POS webhook

- A Store Admin makes a key in **Settings > POS webhook** and gives the Key ID and Secret to the POS company with [pos-webhook.md](pos-webhook.md).
- The POS sends bills to `POST /api/v1/ingest/sales`, signed with HMAC-SHA256 over the timestamp and the body.
- The request is saved in `webhook_events` and answered with 202; the bills are loaded in the background with the same checks as uploads.
- A bill already saved (same store, branch, bill number) is never saved again; a fully repeated request gets 200 `"duplicate": true`.
- The settings page shows the connection, the last sale, requests today and problems (with **Retry**), and has **Send test sale** and **Rotate key**.
- Test it with `tools/pos_simulator.py`.

## Security (Phase 6)

Details and reasons: [ADR 0018](../../docs/decisions/0018-token-storage.md).

- **Refresh tokens** are random strings saved (as SHA-256) in `refresh_tokens`. Each refresh gives a new pair; the old refresh token stops working. A used token sent again later revokes that whole login (possible theft). **Log out** revokes the login on the server. Deactivating a user or resetting the password logs the user out everywhere.
- **Tokens** stay in `localStorage` for FYP-1. httpOnly cookies are planned for deployment (FYP-2).
- **Login limit:** 5 failed logins per email or 30 per IP address in 15 minutes, then 429 with "Try again in N minutes." Counted in `login_attempts` (no Redis). Behind a proxy the IP must come from a trusted header (FYP-2).
- **Restart clean-up:** when the API starts, uploads still `pending` or `processing` become `failed` with "The server restarted while this file was processing. Click Retry." Webhook events still `processing` become `failed` (they have **Retry** too).
- **Upload Retry:** the file is kept in `upload_files` until the upload is done. A failed upload shows **Retry** in Upload history and on the report page. Kept files are deleted after 7 days.
- **Route test:** `tests/test_route_access.py` fails if a route works without login (except login, refresh, logout, invite, password reset, health and the POS webhook) or takes `store_id` from the request outside the Super Admin routes.

## Phase

Built in Phase 1 (setup and login) and Phase 2 (platform and Data Hub). Webhook in Phase 3. Security fixes in Phase 6.

## Other docs

- [decisions.md](decisions.md) – choices made for core
- [criteria.md](criteria.md) – when core is done and how it is measured
- [api.md](api.md) – endpoints
- [integrations.md](integrations.md) – external services
