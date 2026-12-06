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

## Open questions

| Question | When |
|----------|------|
| Refresh token revocation and logout everywhere | Before deployment (July 2027) |
| httpOnly cookies instead of `localStorage` | Before deployment (July 2027) |
| Rate limit on login attempts | Before deployment (July 2027) |
| Resume uploads stuck in `processing` after a server restart | Before deployment |
| Undo a product merge | FYP-2 |
