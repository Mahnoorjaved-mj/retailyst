# 0002 – Folders by app

Date: 2026-12-06
Status: Accepted

## Context

In a monolith, code can be split by layer (all routers together, all pages together) or by app (all Stock code together). Each team member owns one or more apps.

## Decision

Split code by app. Each app has its own folder with backend, frontend and docs:

```
apps/<app>/backend/router.py
apps/<app>/frontend/routes.tsx + pages/
apps/<app>/docs/
```

The parent platform lives in `core/`. Code used by many apps lives in `shared/`.

## Why

- An owner can find and change all of their app's code in one place.
- Fewer merge conflicts, because people work in different folders.
- Clear ownership: each app only edits its own folder.
- Easy to see the size and progress of each app.

## Consequences

- `main.py` includes each app router under `/api/v1/<app>`.
- Core mounts each app's routes from `frontend/routes.tsx`.
- Frontend aliases (`@core`, `@shared`, `@assortment`, `@stock`, `@pricing`, `@assistant`) must be kept in `vite.config.ts` and `tsconfig.json`.
- Changes to `core/` and `shared/` need a teammate review.
