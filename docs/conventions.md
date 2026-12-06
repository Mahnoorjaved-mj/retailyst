# Conventions

Purpose: Shared rules for code, folders, API, Git and docs so the team works the same way.

## Folder ownership

| Folder | Rule |
|--------|------|
| `assortment_app/`, `stock_app/`, `pricing_app/`, `assistant_app/` | The app owner edits only their own app folder. Every child app folder ends with `_app`. |
| `core/` (incl. `core/migrations/`) | Parent platform and database migrations. |
| `requirements/`, `pyproject.toml`, `package.json`, configs | Tooling. Changes need a review from a teammate. |
| `core/` | Changes need a review from a teammate. |
| `shared/` | Changes need a review from a teammate. Used by more than one app. |
| `docs/` | Anyone can edit. Keep it in sync with the code. |

## Naming

| Thing | Style | Example |
|-------|-------|---------|
| Python files and functions | snake_case | `seed_super_admin.py`, `get_current_user` |
| Python classes | PascalCase | `StoreApp`, `LoginRequest` |
| React components | PascalCase `.tsx` | `PageHeader.tsx` |
| Database tables | snake_case, plural | `store_apps`, `audit_log` |
| Git branches | `type/short-name` | `feature/stock-forecast`, `fix/login-error` |

## API

- All routes start with `/api/v1/...`.
- App routes live under `/api/v1/<app>/...`.
- Use plural nouns: `/stores`, `/branches`, `/users`.
- Send and receive JSON.
- The store ID always comes from the token (the logged-in user). Never take it from the URL or body.
- Login errors use one generic message: "Incorrect email or password."

## Git

1. Create a branch for each task from `main`.
2. Make small commits and push each one as soon as it passes the checks. Do not push a lot of work at once.
3. Open a pull request.
4. At least one teammate reviews it.
5. CI must pass.
6. Merge. No direct push to `main`.
7. If a commit cannot be pushed (for example no access), stop and tell the team.

## Commit messages

- Short, simple English.
- Imperative mood: "Add FastAPI skeleton and health route".
- No attribution lines for tools in commit messages.

## Database

- Every database change needs an Alembic migration.
- Update [database.md](database.md) in the same pull request.

## External services and env vars

- Every new external service or env var: update [INTEGRATIONS.md](../INTEGRATIONS.md) and `.env.example`.
- Never commit `.env` or real keys.

## Code quality

| Check | Command |
|-------|---------|
| Python lint | `ruff check .` |
| Python format | `ruff format --check .` |
| Frontend lint | `npm run lint` |
| Tests | `pytest` and `npm test` |
| Build | `npm run build` |

Run these before you open a pull request. CI runs them too.

## Docs

- Every app keeps five files in `docs/`: README, decisions, criteria, api, integrations.
- Short sentences, tables and lists.
- Write "To be decided in Phase X" when something is not decided yet.

## Docs as PDF

- The Markdown files are the source. PDFs are built from them into `docs/pdf/`.
- **At the end of every phase, run `python tools/build_docs_pdf.py` and commit the updated PDFs.**
- CI builds the PDFs as a check (`--check`) but does not commit them.
