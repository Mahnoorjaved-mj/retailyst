# Core (Parent Platform)

Purpose: Describe the parent platform that every Retailyst app runs on.

## What it does

Core holds everything the four apps share: login, stores, branches, users, app switches, the audit log and the way data comes in (Data Hub and POS webhook).

## Who uses it

| Role | Uses core to |
|------|--------------|
| Super admin | Create stores, turn apps on or off per store. |
| Store admin | Manage branches, users and access; upload sales and product files. |
| Staff | Log in and open the apps they have access to. |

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

## How it works

1. A user logs in with email and password.
2. Core checks the password (argon2) and returns an access token and a refresh token.
3. The frontend sends the access token with every request.
4. Core checks the token and that the user is active.
5. From Phase 2, core also checks that the store is active, the app is on, the feature is on and the user has access.
6. The request goes to the app router. The store ID comes from the logged-in user.
7. Important actions are written to the audit log.

## Data it needs

- Phase 1: only the super admin from `.env` (created by `python -m core.scripts.seed_super_admin`).
- Phase 2: store, branch and user details; sales and product files from the store's POS.
- Phase 3: live sales from the POS webhook.

## Code

| Part | Location |
|------|----------|
| Backend | `core/backend/` (config, database, security, deps, models, schemas, routers) |
| Frontend | `core/frontend/` (login, layout, routing) |
| Scripts | `core/scripts/seed_super_admin.py` |
| Tests | `tests/core/` |

## Phase

Built in Phase 1 (setup and login) and Phase 2 (platform and Data Hub). Webhook in Phase 3.

## Other docs

- [decisions.md](decisions.md) – choices made for core
- [criteria.md](criteria.md) – when core is done and how it is measured
- [api.md](api.md) – endpoints
- [integrations.md](integrations.md) – external services
