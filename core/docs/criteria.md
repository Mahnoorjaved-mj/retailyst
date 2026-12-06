# Core Criteria

Purpose: Define when the core platform is done and how we check it.

## Phase 1 – Done when

- [ ] `POST /api/v1/auth/login` returns access and refresh tokens for a correct email and password.
- [ ] Wrong email or wrong password returns 401 with the same message: "Incorrect email or password."
- [ ] An inactive user cannot log in.
- [ ] `POST /api/v1/auth/refresh` returns a new token pair for a valid refresh token.
- [ ] `GET /api/v1/auth/me` returns the current user with a valid token, and 401 without one.
- [ ] Each login writes an `auth.login` row to `audit_log`. Each failed login writes `auth.login_failed`.
- [ ] `GET /api/v1/health` returns status and database state, and 503 when the database is down.
- [ ] Migration `0001_core_tables` creates all five core tables.
- [ ] `python -m core.scripts.seed_super_admin` creates the super admin from `.env`.
- [ ] The React login page works and protected pages redirect to login when not logged in.
- [ ] All tests are green in CI (Ruff, pytest, ESLint, Vitest, build).

## Phase 2 – Done when

- [x] Super Admin can create, edit, suspend and reactivate stores.
- [x] Super Admin can switch apps and features per store and invite the first Store Admin.
- [x] Audit log can be filtered by store and date.
- [x] Store Admin can edit store settings, add and edit branches, invite and deactivate users.
- [x] Store Admin can give a user apps, branches and the three permissions.
- [x] Access checks run in the fixed order and each step returns 403 when it should (tested).
- [x] A user from store A can never read or change store B's branches, users, uploads or data (tested).
- [x] Invite, accept invite, forgot password and reset password work; links work only once.
- [x] Data Hub accepts CSV and Excel, guesses and saves the column mapping, runs every check and shows a report with downloadable rejected rows.
- [x] Duplicate bills are skipped; deleting an upload removes only its rows.
- [x] Product matching suggests pairs and never merges by itself.
- [x] Readiness shows what each app still needs.
- [x] Demo data (about 118,000 sales rows) loads with the expected counts.

## Phase 3 – Done when

Core part (webhook):

- [x] Webhook rejects a wrong signature, a changed body, an unknown or revoked key and an old timestamp (401).
- [x] Sending the same bill twice saves it only once and reports it as a duplicate.
- [x] Bad bills are rejected with the same reasons as file uploads; good bills in the same request are saved.
- [x] A key only ever writes to its own store; Store Admins create and revoke keys; staff cannot.
- [x] `tools/pos_simulator.py` sends signed bills, resends duplicates and tests a bad signature.

Assortment part: To be decided when the existing Assortment dashboard is moved in.

## Evaluation targets

| Metric | Target | How measured |
|--------|--------|--------------|
| Auth tests passing | 100% | pytest in CI |
| Login response time (warm database) | Under 1 second | Manual check with API docs page |
| Cross-store data leaks | 0 | Tests with two stores (`tests/core/test_store.py`, `test_datahub_api.py`) |
| Product name matching on demo data | 10 of 10 planted variants found, 0 false pairs | `tools/make_demo_data.py` + upload |
| Bad rows caught on demo data | 12 of 12 (10 bad rows + 2 duplicate lines) | Demo sales upload report |
| Sales upload time (118,000 rows, local database) | Under 60 seconds | Demo upload |
| Duplicate bills saved by webhook | 0 | Test that sends the same bill twice (Phase 3) |
