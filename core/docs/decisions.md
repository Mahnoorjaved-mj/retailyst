# Core Decisions

Purpose: Record choices made for the core platform, with the date and the reason.

Project-wide decisions are in [docs/decisions](../../docs/decisions/README.md).

| Date | Decision | Reason |
|------|----------|--------|
| 2026-12-06 | Store tokens in browser `localStorage` for Phase 1. Revisit httpOnly cookies before deployment. | Simple to build and test while running locally. Cookies are safer against script attacks and will be reviewed before going live. |
| 2026-12-06 | Hash passwords with argon2 (argon2-cffi). | Modern, recommended method that is slow for attackers to guess. |
| 2026-12-06 | Refresh tokens are stateless for now (no revocation list). | Keeps Phase 1 simple. Logout everywhere and token revocation is an open question for a later phase. |
| 2026-12-06 | The store ID always comes from the token (logged-in user), never from the URL or body. | Stops a user from reading another store's data by changing a request. |
| 2026-12-06 | The super admin has no store (`store_id` is NULL). A check constraint enforces this. | Super admin is our team, not a store user. Every other user must belong to exactly one store. |
| 2026-12-06 | Access token lasts 15 minutes, refresh token 7 days. | Short access tokens limit damage if one leaks; refresh avoids logging in too often. |
| 2026-12-06 | Login errors use one message: "Incorrect email or password." | Does not reveal whether an email exists. |
| 2026-12-06 | Write an audit log row for each login and each failed login. | Lets admins see who logged in and spot attacks. |
| 2026-12-06 | Emails are stored in lower case. | Avoids duplicate accounts that differ only by case. |
| 2026-12-06 | Phase 2: one feature registry (`features.py`) and one access dependency with a fixed order of checks. | Same rule everywhere and the most useful error message. See ADR 0010. |
| 2026-12-06 | Store Admins can open every app and branch of their store and have all permissions; staff need explicit access. | Store owners should never lock themselves out; staff get least access. |
| 2026-12-06 | A Store Admin cannot remove their own admin role or deactivate themselves. | Prevents a store from losing its only admin by mistake. |
| 2026-12-06 | Invites and password resets use one-time links. Only a SHA-256 hash of the token is stored. Invite: 72 hours; reset: 60 minutes. | A leaked database does not leak working links. Short reset window. |
| 2026-12-06 | "Forgot password" always gives the same answer. | Does not reveal which emails have accounts. |
| 2026-12-06 | Without SMTP settings, emails are printed in the backend console. | Development works without an email account. |
| 2026-12-06 | Users of a suspended store get 403 with a clear message (also at login, after a correct password). | They should know why, without revealing anything to strangers. |
| 2026-12-06 | Upload limits: 20 MB, 200,000 rows, `.csv` and `.xlsx`; processing in the background. | Neon free storage and no worker process. See ADR 0009. |
| 2026-12-06 | If one line of a bill is rejected, the whole bill is rejected. Duplicate lines are only dropped. | A half bill gives wrong totals and would block the corrected re-upload. |
| 2026-12-06 | Bills already loaded are skipped by the unique key (store, branch, bill number) with `ON CONFLICT DO NOTHING`. | Re-uploads and overlapping files are safe. |
| 2026-12-06 | Product match threshold 90 (RapidFuzz `token_sort_ratio`, same category only); never merge automatically. | Found all 10 demo variants with no false matches. See ADR 0011. |
| 2026-12-06 | POS webhook signed with HMAC; key secrets derived from `WEBHOOK_SIGNING_SECRET`, never stored; 5-minute timestamp window; same checks and duplicate rule as uploads. | Standard, simple for POS vendors, safe against replays and database leaks. See ADR 0013. |
| 2026-12-06 | A merged product keeps `merged_into_id`, so later uploads with its old SKU or name go to the kept product. | Merging once is enough. |
| 2026-12-07 | Refresh tokens are random strings stored as SHA-256 in `refresh_tokens`, rotated on every use, with reuse detection (replaces the stateless refresh token of 2026-12-06). | Logout and "log out everywhere" really work; a stolen token is useful only until the real user refreshes. See ADR 0018. |
| 2026-12-07 | A used refresh token sent again within 10 seconds is refused without revoking the family. | Two tabs often refresh at the same moment; this must not log the user out. It gives an attacker nothing. |
| 2026-12-07 | Logout, deactivation and password reset revoke refresh tokens. The access token (15 minutes) is not revoked. | Keeps each request free of an extra lookup; `is_active` is still checked on every request. |
| 2026-12-07 | Tokens stay in `localStorage` for FYP-1; httpOnly cookie + CSRF for deployment. | Different origins in development and on free hosting make cookies complex now. See ADR 0018. |
| 2026-12-07 | Login limit: 5 failed per email (since its last success) and 30 per IP in 15 minutes, stored in `login_attempts`; blocked tries are not counted. | Stops password guessing without Redis; waiting is always enough to try again. |
| 2026-12-07 | Uploads and webhook events left running by a restart are marked `failed` at startup; upload files are kept until done (max 7 days) for **Retry**. | No upload stays in `processing` for ever, and the user does not have to find the file again. |

## Open questions

| Question | When |
|----------|------|
| Done in Phase 6: refresh token revocation and logout everywhere (ADR 0018) | – |
| httpOnly cookies instead of `localStorage`: decided to keep `localStorage` for FYP-1, cookies for deployment (ADR 0018) | FYP-2 |
| Done in Phase 6: rate limit on login attempts (ADR 0018) | – |
| Done in Phase 6: uploads stuck after a restart become `failed` with **Retry** (ADR 0018) | – |
| Real client IP behind a proxy (trusted header) for the login limit | FYP-2 (deployment) |
| Undo a product merge | FYP-2 |
