# 0010 – Feature registry and access order

Date: 2026-12-06
Status: Accepted

## Context

Each store can use some apps and features and not others. Each staff user can use some apps and branches. Every app route must check this the same way, and nobody may see another store's data.

## Decision

1. **One registry:** `core/backend/features.py` lists every app key and feature key with a label and a default (on or off). Store switches are saved in `store_apps` and `store_features`. No row = the default.
2. **One dependency:** `require_access(app_key, feature_key=None, branch_param=None)` in `core/backend/deps.py`. App routes use it.
3. **Fixed order of checks.** The first "no" stops the request with **403** and a clear message:

| Step | Check | Message (example) |
|------|-------|-------------------|
| 1 | Store is active | "Your store is suspended." |
| 2 | App is on for the store | "The Stock app is turned off for your store." |
| 3 | Feature is on for the store | "The feature 'Demand forecast' is turned off." |
| 4 | User has the app | "You do not have access to the Stock app." |
| 5 | User has the branch | "You do not have access to this branch." |

4. **Roles:** Super Admin skips all checks (has no store). Store Admin skips steps 4 and 5 (all apps and branches of their own store). Staff need rows in `user_app_access` and `user_branch_access`.
5. **Store ID** always comes from the logged-in user, never from the URL or body.

## Why

- One place to add a new feature, and the same rule everywhere.
- A fixed order gives the most useful message: if the store is suspended, that is the real reason, not a missing app.
- Defaults mean a new store works without setting every switch.

## Consequences

- New features must be added to `features.py` before routes use them.
- Defaults: all four apps on; `assistant.daily_brief` and `assistant.whatsapp` off.
- The sidebar uses `GET /auth/me` → `apps` (apps that are on and given to the user). The backend still checks every request.
