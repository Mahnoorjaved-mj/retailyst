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

## Open questions

| Question | When |
|----------|------|
| Refresh token revocation and logout everywhere | To be decided in Phase 2 |
| httpOnly cookies instead of `localStorage` | Before deployment (July 2027) |
| Rate limit on login attempts | To be decided in Phase 2 |
