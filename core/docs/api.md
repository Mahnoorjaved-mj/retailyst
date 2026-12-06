# Core API

Purpose: List the core platform endpoints, who can call them and what they return.

Live docs: http://localhost:8000/docs when the backend is running.

## Endpoints (Phase 1)

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/api/v1/health` | None | Returns `{status, app, version, database}`. Returns 503 if the database is down. |
| POST | `/api/v1/auth/login` | None | Body `{email, password}`. Returns `{access_token, refresh_token, token_type, expires_in, user}`. |
| POST | `/api/v1/auth/refresh` | Refresh token in body | Body `{refresh_token}`. Returns a new token pair. |
| GET | `/api/v1/auth/me` | Bearer access token | Returns the current user. 401 without a valid token. |

## Details

### Login

- Wrong email or wrong password: 401 with `"Incorrect email or password."` (same message for both).
- Success writes `auth.login` to `audit_log`. Failure writes `auth.login_failed`.
- `token_type` is `bearer`. `expires_in` is the access token life in seconds.

### Auth header

Send the access token on every protected request:

```
Authorization: Bearer <access_token>
```

### Tokens

| Token | Life | Used for |
|-------|------|----------|
| Access | 15 minutes (`JWT_ACCESS_MINUTES`) | Calling protected endpoints |
| Refresh | 7 days (`JWT_REFRESH_DAYS`) | Getting a new token pair |

Refresh is stateless. There is no revocation list yet.

## App ping endpoints

Each app has a ping route that needs login. These are documented in each app's `api.md`.

| Method | Path | Auth |
|--------|------|------|
| GET | `/api/v1/assortment/ping` | Bearer access token |
| GET | `/api/v1/stock/ping` | Bearer access token |
| GET | `/api/v1/pricing/ping` | Bearer access token |
| GET | `/api/v1/assistant/ping` | Bearer access token |

## Planned endpoints

- Stores, branches, users, app switches, user access, Data Hub uploads: To be decided in Phase 2.
- POS sales webhook: To be decided in Phase 3.
