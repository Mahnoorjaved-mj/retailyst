# 0002 – Folders by app

Date: 2026-12-06 (changed 2026-12-06)
Status: Accepted, changed

## Context

In a monolith, code can be split by layer (all routers together, all pages together) or by app (all Stock code together). Each team member owns one or more apps.

## Decision

Split code by app. The apps sit **directly in the repo root, next to `core/`**. Each app has its own folder with backend, frontend and docs:

```
retailyst/
  core/          parent platform
  assortment_app/    backend/router.py, frontend/routes.tsx + pages/, docs/
  stock_app/         same
  pricing_app/       same
  assistant_app/     same
  shared/        code used by more than one app
```

The parent platform lives in `core/`. Code used by many apps lives in `shared/`.

## Why

- An owner can find and change all of their app's code in one place.
- Fewer merge conflicts, because people work in different folders.
- Clear ownership: each app only edits its own folder.
- Easy to see the size and progress of each app.

## Change on 2026-12-06

- **Before:** the four apps were inside an `apps/` folder (`apps/<app>/...`).
- **Now:** the apps sit directly in the repo root (`<app>/...`).
- **Reason:** the team wants one root with all parts visible at the top level.
- Folders were moved with `git mv`, so file history is kept. Python imports changed from `apps.<app>.` to `<app>.`.

## Change on 2026-12-06 (later the same day)

- App folders got an `_app` suffix: `assortment_app/`, `stock_app/`, `pricing_app/`, `assistant_app/`.
- **Reason:** the team wants to see at a glance which folders are child apps.
- `-app` was not possible: Python package names cannot contain `-`. App keys and API paths stay short (`/api/v1/stock`).

## Consequences

- `main.py` includes each app router under `/api/v1/<app>`.
- Core mounts each app's routes from `frontend/routes.tsx`.
- Frontend aliases (`@core`, `@shared`, `@assortment`, `@stock`, `@pricing`, `@assistant`) must be kept in `vite.config.ts` and `tsconfig.json`.
- Changes to `core/` and `shared/` need a teammate review.
