# Core API

Purpose: List the core platform endpoints, who can call them and what they return.

Live docs: http://localhost:8000/docs when the backend is running. All paths start with `/api/v1`.

## Who can call what

| Label | Meaning |
|-------|---------|
| Public | No token |
| User | Any logged-in user (`Authorization: Bearer <access_token>`) |
| Super | Super Admin only |
| Store user | A user of an **active** store (Store Admin or staff) |
| Store admin | Store Admin of an active store |
| Uploader | Store user with the `can_upload` permission (Store Admins always have it) |

The store is always the logged-in user's store. It is never taken from the URL or body.

## Health and auth

| Method | Path | Who | Description |
|--------|------|-----|-------------|
| GET | `/health` | Public | `{status, app, version, database}`. 503 if the database is down |
| POST | `/auth/login` | Public | `{email, password}` → `{access_token, refresh_token, token_type, expires_in, user}`. 401 wrong login (same message for both); 403 store suspended |
| POST | `/auth/refresh` | Public | `{refresh_token}` → new token pair |
| GET | `/auth/me` | User | User + `store_name`, `apps` (apps the user can open) and `permissions` |
| POST | `/auth/accept-invite` | Public | `{token, password}` (8+ characters) → logs the user in. 400 if the link is wrong, used or expired |
| POST | `/auth/forgot-password` | Public | `{email}` → 202 with the same message for every email |
| POST | `/auth/reset-password` | Public | `{token, password}` → message. 400 if the link is wrong, used or expired |

## Super Admin (`/admin`)

| Method | Path | Description |
|--------|------|-------------|
| GET | `/admin/stores?search=&status=` | List stores (search by name, filter `active` / `suspended`) |
| POST | `/admin/stores` | Create a store: `name, country, currency, timezone, date_format, tax_mode, week_start` |
| GET | `/admin/stores/{id}` | Store with `branch_count` and `user_count` |
| PATCH | `/admin/stores/{id}` | Change any store setting |
| POST | `/admin/stores/{id}/suspend` | Suspend: users of the store get 403 |
| POST | `/admin/stores/{id}/reactivate` | Reactivate |
| GET | `/admin/stores/{id}/users` | Users of the store, with status `active` / `invited` / `inactive` |
| POST | `/admin/stores/{id}/store-admin` | `{email, full_name}`: create the Store Admin and email an invite. 409 if the email exists |
| GET | `/admin/stores/{id}/apps` | Apps and their features with `enabled` and `default` |
| PUT | `/admin/stores/{id}/apps/{app_key}` | `{enabled}` |
| PUT | `/admin/stores/{id}/features/{feature_key}` | `{enabled}` |
| GET | `/admin/audit-log?store_id=&date_from=&date_to=&action=&limit=&offset=` | Audit log, newest first |

## Store Admin (`/store`)

| Method | Path | Who | Description |
|--------|------|-----|-------------|
| GET | `/store` | Store user | Store settings |
| PATCH | `/store` | Store admin | Change name, country, currency, time zone, date format, tax mode, week start |
| GET | `/store/branches` | Store user | Branches (staff see only their branches) |
| POST | `/store/branches` | Store admin | `{code, name}`. The code must match the code in POS files. 409 if used |
| PATCH | `/store/branches/{id}` | Store admin | Change code or name |
| GET | `/store/users` | Store admin | Users of the store |
| POST | `/store/users` | Store admin | `{email, full_name, role}` (`staff` or `store_admin`): create and email an invite |
| PATCH | `/store/users/{id}` | Store admin | Change name, role or active. You cannot remove your own admin rights |
| POST | `/store/users/{id}/deactivate` | Store admin | Deactivate (the user cannot log in) |
| POST | `/store/users/{id}/resend-invite` | Store admin | New invite link (old one stops working) |
| GET | `/store/users/{id}/access` | Store admin | `{apps, branch_ids, can_upload, can_use_whatsapp, can_approve, note}` |
| PUT | `/store/users/{id}/access` | Store admin | Replace the user's apps, branches and permissions |

## Data Hub (`/data`)

| Method | Path | Who | Description |
|--------|------|-----|-------------|
| POST | `/data/uploads/preview` | Uploader | Multipart `kind`, `file`. Header, 20 sample rows, fields, guessed and saved mapping, problems |
| GET | `/data/mappings/{kind}` | Store user | Saved mapping. 404 if none |
| PUT | `/data/mappings/{kind}` | Uploader | `{mapping: {field: column}}`. 422 if a required field is missing |
| POST | `/data/uploads` | Uploader | Multipart `kind`, `file`, optional `mapping` (JSON). 202; processed in the background |
| GET | `/data/uploads?kind=&limit=` | Store user | Upload history |
| GET | `/data/uploads/{id}` | Store user | Status and counts: `rows_total, rows_ok, rows_bad, rows_skipped, message` |
| GET | `/data/uploads/{id}/errors.csv` | Store user | Rejected rows: row, column, reason and the original values |
| DELETE | `/data/uploads/{id}` | Uploader | Remove every row from this upload. 409 while processing |
| GET | `/data/readiness` | Store user | Per app: `enabled, ready, missing` |
| GET | `/data/limits` | User | `{max_file_mb, max_rows}` |
| GET | `/data/templates/{kind}.csv` | User | Example file for `sales`, `products` or `stock` |
| GET | `/data/product-matches?status=new` | Store user | Suggested pairs with score (`new`, `merged`, `rejected`) |
| POST | `/data/product-matches/{id}/merge` | Uploader | `{keep: "a" \| "b"}`. Moves sales, stock and costs to the kept product |
| POST | `/data/product-matches/{id}/reject` | Uploader | Not the same product. Not suggested again |

Rules, checks and limits: [README.md](README.md#data-hub-rules).

## App routes

Each app has `GET /{app}/ping`. It uses the access check (store active → app on → user has the app). Details in each app's `api.md`.

## Errors

| Code | When |
|------|------|
| 400 | Bad file or invalid link |
| 401 | Missing or expired token, wrong login |
| 403 | Not allowed (role, permission, store suspended, app or feature off, no access) |
| 404 | Not found **or belongs to another store** |
| 409 | Duplicate (email, branch code) or wrong state |
| 422 | Invalid input |

## POS webhook (Phase 3)

| Method | Path | Who | Description |
|--------|------|-----|-------------|
| GET | `/store/webhook-keys` | Store admin | Keys of the store (no secrets) |
| POST | `/store/webhook-keys` | Store admin | `{label}` → key with `key_id`, `secret` (shown once) and `endpoint`. 503 if the server has no `WEBHOOK_SIGNING_SECRET` |
| POST | `/store/webhook-keys/{id}/revoke` | Store admin | The key stops working at once |
| POST | `/webhooks/pos/sales` | POS (signed) | Send 1–500 bills. No user token: signed with HMAC (below) |

### Sending sales

Headers:

```
X-Retailyst-Key: whk_...
X-Retailyst-Timestamp: 1765000000
X-Retailyst-Signature: sha256=<hex of HMAC-SHA256(secret, "<timestamp>.<raw body>")>
```

Body:

```json
{
  "bills": [
    {
      "branch_code": "BR01",
      "bill_no": "BR01-000123",
      "sold_at": "2026-12-06T14:30:00+05:00",
      "is_refund": false,
      "lines": [
        {"sku": "SKU-00001", "product": "Nestle Milk Pak 1L", "qty": 2, "unit_price": 280.0, "discount": 0}
      ]
    }
  ]
}
```

Reply `200`: `{"received": 1, "accepted": 1, "duplicates": 0, "rejected": []}`. A bill sent again is counted in `duplicates` and not saved twice. Rejected bills list their reasons (same checks as file uploads).

| Code | When |
|------|------|
| 401 | Missing headers, unknown or revoked key, wrong signature, timestamp more than 5 minutes off |
| 403 | Store suspended |
| 413 | Body over 2 MB |
| 422 | Wrong JSON shape |
| 503 | `WEBHOOK_SIGNING_SECRET` not set on the server |

Rules and reasons: [ADR 0013](../../docs/decisions/0013-pos-webhook-hmac.md).
