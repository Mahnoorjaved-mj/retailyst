# 0012 – Clean repo root

Date: 2026-12-06
Status: Accepted

## Context

After Phase 2 the repo root had many loose files: `main.py`, `alembic.ini`, `migrations/`, two requirements files, two TypeScript configs, Prettier and Vitest setup files and a `dist/` build folder. A new team member could not see the main parts at a glance.

## Decision

Only move or merge files. No behaviour change.

| Before | After |
|--------|-------|
| `main.py` | `core/backend/main.py` (start with `uvicorn core.backend.main:app --reload`) |
| `migrations/` | `core/migrations/` |
| `alembic.ini` | `[tool.alembic]` in `pyproject.toml` (Alembic 1.16+). Commands stay the same: `alembic upgrade head` |
| `requirements.txt`, `requirements-dev.txt` | `requirements/base.txt`, `requirements/dev.txt` (dev includes base) |
| `vitest.setup.ts` | `shared/frontend/test/setup.ts` |
| `tsconfig.node.json` | merged into `tsconfig.json` |
| `.prettierrc.json` | `"prettier"` key in `package.json` |
| root `dist/` | `core/frontend/dist/` (git-ignored) |
| `assortment/`, `stock/`, `pricing/`, `assistant/` | `assortment_app/`, `stock_app/`, `pricing_app/`, `assistant_app/` |
| – | `.vscode/settings.json` hides generated folders for everyone |

`.prettierignore` stays: it skips Markdown files, `package-lock.json` and `ml/`, which `.gitignore` does not cover.

## Why

- The root shows the parts of the project: platform, four apps, shared code, docs, ML, tools, tests.
- Everything that belongs to the platform (entry point, migrations) lives in `core/`.
- The `_app` suffix shows which folders are child apps. Python does not allow `-` in package names.

## Consequences

- New commands: `uvicorn core.backend.main:app --reload` and `pip install -r requirements/dev.txt`. Updated in README, `docs/setup.md` and CI.
- Python imports for apps are `assortment_app.backend...` and so on. App keys, API paths (`/api/v1/stock`) and frontend aliases (`@stock`) did not change.
- Every moved file was moved with `git mv`, so its history is kept.
