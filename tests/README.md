# Tests

Backend tests (pytest). Frontend tests live next to their components.

## Layout

| Path | What goes here |
|------|----------------|
| `core/` | Tests for the parent platform (auth, health, ...) |
| `test_app_ping.py` | Tests for the four app routes. Add `tests/<app>_app/` when an app gets real features. |
| `fixtures/` | Small sample files for tests (created when first needed) |
| `conftest.py` | Shared setup and fixtures |
| `helpers.py` | Small helpers, e.g. `login()` and `auth_header()` |

## How the test database works

- `conftest.py` reads `TEST_DATABASE_URL` from the environment or `.env`.
- It rebuilds the schema from the Alembic migrations at the start of the run.
- It deletes all rows after each test.
- **All data in `TEST_DATABASE_URL` is deleted.** Never point it at the main database.

## Run the tests

From the repo root, with the venv active:

```powershell
pytest                            # all backend tests
pytest tests/core/test_auth.py    # one file
```

## Frontend tests

Frontend tests sit next to the component as `*.test.tsx` (for example `core/frontend/pages/LoginPage.test.tsx`). Run them with:

```powershell
npm test
```
