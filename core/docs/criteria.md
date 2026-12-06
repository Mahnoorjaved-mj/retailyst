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

To be decided in Phase 2. Draft list:

- [ ] Super admin can create stores and turn apps on or off.
- [ ] Store admin can manage branches and users.
- [ ] A user from store A can never see data from store B (tested).
- [ ] Data Hub accepts CSV and Excel, maps columns, checks data and shows an upload report.

## Phase 3 – Done when

To be decided in Phase 3. Draft list:

- [ ] Webhook rejects requests with a wrong HMAC signature.
- [ ] Sending the same bill twice saves it only once.

## Evaluation targets

| Metric | Target | How measured |
|--------|--------|--------------|
| Auth tests passing | 100% | pytest in CI |
| Login response time (warm database) | Under 1 second | Manual check with API docs page |
| Cross-store data leaks | 0 | Tests with two stores (from Phase 2) |
| Product name matching accuracy | To be decided in Phase 2 | Labelled sample of uploaded names |
| Duplicate bills saved by webhook | 0 | Test that sends the same bill twice (Phase 3) |
