# 0018 – Token storage, refresh rotation and login limits

Date: 2026-12-07
Status: Accepted

## Context

Until Phase 6, refresh tokens were JWTs that the server did not remember. Logout only removed them from the browser, so a stolen refresh token kept working for 7 days. Tokens are kept in browser `localStorage`, which any script on the page can read (an XSS bug would leak them). Login had no limit on wrong passwords. Uploads run as FastAPI background tasks, so a server restart could leave an upload in `processing` for ever.

## Decision

1. **Refresh tokens live in the database** (`refresh_tokens`).
   - A refresh token is a random string (`rt_` + 48 random bytes), **not a JWT**. Only its SHA-256 is stored, so a leaked database gives no working tokens.
   - Each login starts a new **family**. `POST /auth/refresh` accepts a token only if it is known, not used, not revoked and not expired. It marks the token used and returns a new pair in the same family (**rotation**).
   - **Reuse detection:** a token that was already used is refused. If it comes back more than `REFRESH_REUSE_GRACE_SECONDS` (10) after its first use, someone else may have a copy, so the whole family is revoked and both sides must log in again. Inside the 10 seconds it is only refused, because two tabs of the same browser often refresh at the same moment. The frontend then sees that the other tab already saved a new pair and uses it.
   - `POST /auth/logout {refresh_token}` revokes the family (204, also when called twice). Deactivating a user and resetting the password revoke all of the user's tokens.
   - The access token stays a JWT for 15 minutes. It is not checked against the database, so after a revoke it can still work for up to 15 minutes. The user check in every request (`is_active`) still blocks deactivated users at once.
2. **Tokens stay in `localStorage` for FYP-1.** httpOnly cookies with a CSRF token are planned for FYP-2 / deployment.
3. **Login rate limit in the database** (`login_attempts`, no Redis): at most 5 failed logins per email (counted since that email's last successful login) and 30 per IP address in 15 minutes. Then 429 "Too many failed logins. Try again in N minutes." with a `Retry-After` header. Blocked tries are not checked and not counted. Rows older than one day are deleted every hour.
4. **Startup clean-up and Retry for uploads.** When the API starts, uploads in `pending` or `processing` become `failed` ("The server restarted while this file was processing. Click Retry.") and webhook events in `processing` become `failed`. The uploaded file is kept in `upload_files` until the upload is `done`, so a failed upload can be retried (`POST /data/uploads/{id}/retry`). Kept files are deleted after 7 days.

## Why

- Rotation plus reuse detection is the standard way (OAuth 2.0 security best practice) to make a stolen refresh token useful for a short time only, and logout becomes real.
- An opaque token is simpler than a JWT with a `jti`: the database row is the only truth, and there is nothing to decode.
- **Why not cookies now:** the frontend (Vite, port 5173) and the API (port 8000) are on different origins in development and will likely be on different domains on free hosting (for example Vercel and Render). Cross-site cookies need `SameSite=None; Secure`, HTTPS everywhere, careful CORS and a CSRF token on every change request. That is a lot of moving parts before we even have a deployment. With short access tokens, rotation and reuse detection, the damage of a leaked token is already small. React also escapes output by default, and we do not use `dangerouslySetInnerHTML`, which lowers the XSS risk.
- **Why cookies later:** an httpOnly cookie cannot be read by scripts, so XSS cannot steal the refresh token. When the app is deployed on one domain (or a sub-domain of the API), we move the refresh token to an httpOnly, `Secure`, `SameSite=Strict` cookie on `/api/v1/auth` and add a CSRF check.
- Rate limits in PostgreSQL cost one extra query per login and need no new service (ADR 0005).
- The 10-second grace stops users with several tabs from being logged out by accident. It does not help an attacker: a reused token never gives new tokens.

## Consequences

- `/auth/refresh` and `/auth/login` now write to the database (one row per login and per refresh).
- The IP address is `request.client.host`. Behind a proxy (Render, Koyeb, Cloudflare) this is the proxy's address, so the per-IP limit would count all users together. Before deployment (FYP-2) we must read the real IP from a trusted proxy header (for example `X-Forwarded-For` set by the host) and only trust it from the proxy.
- Anyone who knows a user's email can lock that email for 15 minutes by typing wrong passwords. This is accepted for now; the lock is short and the per-IP limit slows this down.
- Run the API with one worker (ADR 0014): the startup clean-up of one worker would otherwise stop uploads that another worker is still processing.
- Failed upload files use Neon storage (up to 20 MB each) for at most 7 days.
- A route test (`tests/test_route_access.py`) checks that every route needs a logged-in user except a short allow-list, and that only Super Admin routes take a `store_id` from the request.
