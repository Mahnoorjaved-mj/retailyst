# Tech Stack

Purpose: List every tool and library in Retailyst with one line on why we chose it.

## Backend

| Tool | Why |
|------|-----|
| Python 3.12 | Stable, fast, and the main language for data science libraries. |
| FastAPI | Simple, fast web framework with automatic API docs at `/docs`. |
| Pydantic v2 | Checks request and response data with clear error messages. |
| pydantic-settings | Reads settings from `.env` with type checks. |
| SQLAlchemy 2 (sync) | Mature ORM. Sync mode is simpler to write and test. |
| Alembic | Versioned database migrations that work with SQLAlchemy. |
| psycopg 3 | Modern PostgreSQL driver for Python. |

## Authentication

| Tool | Why |
|------|-----|
| PyJWT | Creates and checks JWT tokens. Access token lasts 15 minutes, refresh token 7 days. |
| argon2-cffi | Argon2 is a modern, recommended password hashing method. |

## Database

| Tool | Why |
|------|-----|
| PostgreSQL on Neon (free plan) | Real PostgreSQL in the cloud, no install, free branches for tests. |

Notes: Neon needs `sslmode=require`. The free compute sleeps after 5 minutes idle, so the engine uses `pool_pre_ping` to avoid broken connections.

## Frontend

| Tool | Why |
|------|-----|
| React 19 + TypeScript | Popular UI library; types catch mistakes early. |
| Vite | Very fast dev server and build. |
| Tailwind CSS v4 | Style directly in markup, no separate CSS files to manage. |
| React Router | Page routing; each app adds its own routes. |
| TanStack Query | Fetching, caching and loading states for API data. |

## Testing

| Tool | Why |
|------|-----|
| pytest + httpx2 | Standard Python testing; FastAPI's TestClient uses httpx2 to call the API in tests. |
| Vitest + Testing Library | Fast tests that work with Vite; tests components like a user would. |

## Code quality

| Tool | Why |
|------|-----|
| Ruff | One fast tool for Python lint and format. |
| ESLint + Prettier | Standard lint and format for TypeScript and React. |

## CI

| Tool | Why |
|------|-----|
| GitHub Actions | Free for our repo. Runs Ruff, pytest (with a postgres:16 service container), ESLint, Vitest and `npm run build` on every pull request. |

## Added later

| Tool | Phase | Why |
|------|-------|-----|
| RapidFuzz | Phase 2 | Fast fuzzy matching of product names in uploads. |
| Gemini API, Groq API | Phase 5 | Free LLM keys for the AI Assistant. |

## Rule

Free tools only. See [decisions/0004-free-tools-only.md](decisions/0004-free-tools-only.md).
