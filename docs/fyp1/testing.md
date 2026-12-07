# Testing

Purpose: how Retailyst is tested for FYP-1: the kinds of tests, the test databases, what is mocked, the CI jobs and the number of tests per folder.

## Approach

| Kind                   | Tool                        | Needs a database | What it covers                                                                                                                              |
| ---------------------- | --------------------------- | ---------------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| Backend unit tests     | pytest                      | No               | Algorithms and rules on hand-made data: Data Hub checks, mining, forecasts, reorder formula, elasticity, price rules, LLM adapters, grading |
| Backend database tests | pytest + FastAPI TestClient | Yes              | API routes end to end: access matrix, multi-tenant isolation, uploads, webhook, runs, storage caps, security                                |
| Route access test      | pytest                      | No               | Every route needs login, and no route takes the store ID from the request (`tests/test_route_access.py`)                                    |
| Frontend tests         | Vitest + Testing Library    | No               | Pages and guards as a user sees them: login, upload wizard, access guards, app pages, charts, chat                                          |
| Model evaluation       | Scripts in `ml/eval/`       | Optional         | Accuracy against baselines (not part of the test suite; see [results.md](results.md))                                                       |

### Unit tests without a database

Since Phase 3, unit tests run without a database (`CHANGELOG.md`). `tests/conftest.py` reads `TEST_DATABASE_URL`. When it is not set, the database fixture skips its tests with the reason "TEST_DATABASE_URL is not set", and every unit test still runs.

```powershell
.\.venv\Scripts\Activate.ps1
pytest tests/stock_app/test_stock_units.py
```

### Database tests on a Neon test database

Source: `tests/conftest.py`, `tests/README.md`, ADR 0003.

- `TEST_DATABASE_URL` points to a separate test database. Locally this is Neon (`retailyst_test`, `PROGRESS.md`); in CI it is a `postgres:16` container.
- At the start of a run the schema is dropped and rebuilt from the Alembic migrations, so every run also tests migrations `0001`–`0011`.
- After each test all tables are emptied with one `TRUNCATE` (one round trip, which matters on a remote database).
- The tests stop at once if `TEST_DATABASE_URL` is the same as `DATABASE_URL`. **All data in the test database is deleted.**
- The full suite on Neon is slow from Pakistan, because the Neon project is in us-east-2 (`PROGRESS.md`, open question 12).

### Route access test

`tests/test_route_access.py` needs no database. It looks at every API route and its dependencies (ADR 0018):

- Every route needs a logged-in user, except a short allow-list: health, login, refresh, logout, accept invite, forgot password, reset password and the POS webhook (which is signed with HMAC instead, ADR 0013).
- Only Super Admin routes (`/api/v1/admin/`) may take a `store_id` from the URL or query.
- Admin routes are Super Admin only.

### Isolation and access tests

Multi-tenant isolation is tested in every app with two stores, for example `test_other_store_never_sees_these_results` in Stock (`stock_app/docs/criteria.md`) and "Other Mart" in the AI Assistant tests, whose "Tea" sales must never show up (`tests/assistant_app/conftest.py`). The access matrix tests each step of the fixed access order with 403 (ADR 0010).

## What is mocked

| Part                   | How it is replaced in tests                                                                                                                            | Source                                       |
| ---------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------- |
| LLM providers          | `FakeProvider`: scripted replies (text, tool call or error), no network, every call recorded. Used for fallback, "busy", tool-call limit and API tests | `assistant_app/backend/llm/fake.py`          |
| Gemini and Groq HTTP   | `httpx.MockTransport` returns fixed responses (tool calls, 429, timeout), so the adapters are tested without keys                                      | `tests/assistant_app/test_llm.py`            |
| Email                  | Without SMTP, emails go to a console outbox (`console_outbox`) that tests read and clear                                                               | `core/backend/email.py`, `tests/conftest.py` |
| Scheduler              | Off when `ENV=test`; tests call the job functions directly                                                                                             | ADR 0014, `tests/conftest.py`                |
| AI Assistant test data | A small store "Chat Mart" with known sales, so every expected number is known by hand                                                                  | `tests/assistant_app/conftest.py`            |

No test needs an API key. The real-provider evaluation (`ml/eval/assistant_eval.py`) is separate and has not run yet (`assistant_app/docs/results.md`).

## Test counts

Counted on 7 Dec 2026:

- **Test functions:** `grep -c "def test_"` per file.
- **Collected:** `.venv\Scripts\python -m pytest --collect-only -q` (257 tests; some tests are parametrized, so this is higher than the number of functions).
- **Run without a database:** `pytest` with no test database: 100 passed, 157 skipped.

### Backend, per folder

| Folder                  | Files | Test functions | Collected | Run without a database | Need the database |
| ----------------------- | ----- | -------------- | --------- | ---------------------- | ----------------- |
| `tests/core/`           | 12    | 119            | 141       | 36                     | 105               |
| `tests/assortment_app/` | 2     | 25             | 30        | 8                      | 22                |
| `tests/stock_app/`      | 2     | 26             | 26        | 18                     | 8                 |
| `tests/pricing_app/`    | 2     | 27             | 27        | 19                     | 8                 |
| `tests/assistant_app/`  | 3     | 21             | 21        | 15                     | 6                 |
| `tests/` (root files)   | 2     | 6              | 12        | 4                      | 8                 |
| **Total**               | 23    | **224**        | **257**   | **100**                | **157**           |

### Backend, per file

| File                                    | Test functions | Collected | Database                  |
| --------------------------------------- | -------------- | --------- | ------------------------- |
| `core/test_access.py`                   | 12             | 12        | Yes                       |
| `core/test_admin.py`                    | 7              | 7         | Yes                       |
| `core/test_app_state.py`                | 3              | 3         | Yes                       |
| `core/test_auth.py`                     | 8              | 8         | Yes                       |
| `core/test_datahub_api.py`              | 21             | 23        | Yes                       |
| `core/test_datahub_units.py`            | 15             | 35        | No                        |
| `core/test_health.py`                   | 1              | 1         | Yes                       |
| `core/test_home.py`                     | 2              | 2         | Yes                       |
| `core/test_invites.py`                  | 7              | 7         | Yes                       |
| `core/test_security.py`                 | 7              | 7         | Yes                       |
| `core/test_store.py`                    | 12             | 12        | Yes                       |
| `core/test_webhook.py`                  | 24             | 24        | Yes (1 test runs without) |
| `assortment_app/test_assortment_api.py` | 17             | 22        | Yes                       |
| `assortment_app/test_mining.py`         | 8              | 8         | No                        |
| `stock_app/test_stock_api.py`           | 8              | 8         | Yes                       |
| `stock_app/test_stock_units.py`         | 18             | 18        | No                        |
| `pricing_app/test_algorithms.py`        | 19             | 19        | No                        |
| `pricing_app/test_pricing_api.py`       | 8              | 8         | Yes                       |
| `assistant_app/test_assistant_api.py`   | 6              | 6         | Yes                       |
| `assistant_app/test_eval_grading.py`    | 3              | 3         | No                        |
| `assistant_app/test_llm.py`             | 12             | 12        | No                        |
| `test_app_ping.py`                      | 2              | 8         | Yes                       |
| `test_route_access.py`                  | 4              | 4         | No                        |

### Frontend (Vitest)

`npm test` on 7 Dec 2026: 13 test files, 37 tests, all passed.

| Folder                     | Files | Tests  | Pages and parts tested                                         |
| -------------------------- | ----- | ------ | -------------------------------------------------------------- |
| `core/frontend/`           | 5     | 10     | Login, auth provider, app guard, upload wizard, upload history |
| `assortment_app/frontend/` | 2     | 7      | Overview, Bought together                                      |
| `stock_app/frontend/`      | 2     | 5      | Overview, Reorder list                                         |
| `pricing_app/frontend/`    | 2     | 7      | Overview, Price suggestions                                    |
| `assistant_app/frontend/`  | 1     | 5      | Chat page                                                      |
| `shared/frontend/`         | 1     | 3      | Charts                                                         |
| **Total**                  | 13    | **37** |                                                                |

### Growth over the phases

| When                 | Backend tests | Frontend tests | Source        |
| -------------------- | ------------- | -------------- | ------------- |
| End of Phase 1       | 17            | 2              | `PROGRESS.md` |
| End of Phase 2       | 113           | 8              | `PROGRESS.md` |
| 7 Dec 2026 (Phase 6) | 257 collected | 37             | This file     |

## CI jobs

File: `.github/workflows/ci.yml`. Runs on every pull request and every push to `main`.

| Job                                | Runs on                                    | Steps                                                                                                                                              |
| ---------------------------------- | ------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| Backend (Ruff + pytest)            | Ubuntu, Python 3.12, `postgres:16` service | `ruff check .`, `ruff format --check .`, `pytest` (all tests, on the container database), docs PDF build check (`tools/build_docs_pdf.py --check`) |
| Frontend (ESLint + Vitest + build) | Ubuntu, Node 24                            | `npm run lint`, `npm run format:check`, `npm test`, `npm run build` (type check, then Vite build)                                                  |

CI needs no secrets: it sets its own `TEST_DATABASE_URL` and a CI-only `JWT_SECRET` (`INTEGRATIONS.md`).

## Run the checks locally (Windows PowerShell)

```powershell
.\.venv\Scripts\Activate.ps1
ruff check .
ruff format --check .
pytest                       # needs TEST_DATABASE_URL; without it only unit tests run
pytest --collect-only -q     # count tests, no database needed
npm run lint
npm run format:check
npm test
npm run build
```

## Limits

- The full backend suite on the Neon test database is slow from Pakistan (`PROGRESS.md`, open question 12). CI uses a local container, so it is faster there.
- No load tests yet. "More tests, load checks, bug fixes" is FYP-2 work (`docs/roadmap.md`).
- The AI Assistant is tested with a fake provider only. Its accuracy with real models is not measured yet (`assistant_app/docs/results.md`).
