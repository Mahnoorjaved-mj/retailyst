# Retailyst

Retailyst – a data analyst for medium-size retail stores, in the form of software.

[![CI](https://github.com/Mahnoorjaved-mj/retailyst/actions/workflows/ci.yml/badge.svg)](https://github.com/Mahnoorjaved-mj/retailyst/actions/workflows/ci.yml)

## Contents

- [About the project](#about-the-project)
- [The platform and its apps](#the-platform-and-its-apps)
- [Key features](#key-features)
- [Architecture](#architecture)
- [Tech stack](#tech-stack)
- [Folder structure](#folder-structure)
- [Getting started (Windows)](#getting-started-windows)
- [Environment variables](#environment-variables)
- [Running tests and checks](#running-tests-and-checks)
- [Documentation](#documentation)
- [Roadmap and status](#roadmap-and-status)
- [Screenshots](#screenshots)
- [How we work](#how-we-work)
- [Team](#team)
- [License](#license)

## About the project

### The problem

Retail stores record every sale in their POS (point of sale) system. Most of them never use this data. Decisions about what to stock, what to reorder and what price to set are made by feel.

### The solution

Retailyst is one platform with four apps. All apps work on the same store data:

- **Assortment** – what sells together.
- **Stock** – what to reorder and when.
- **Pricing** – margins and better prices.
- **AI Assistant** – answers in plain language.

The store uploads its data once. Every app uses it.

### Who it is for

Medium-size retail stores with 1 to 20 branches, for example:

- Supermarkets
- Pharmacy chains
- Bakery chains

This is a Final Year Project at Muhammad Ali Jinnah University (MAJU), Karachi.

## The platform and its apps

| Part | What it does | Main method | Folder |
|------|--------------|-------------|--------|
| Parent platform (core) | Login, stores, branches, users, access and data upload for all apps. | JWT auth, role and access checks, Data Hub (CSV/Excel checks, RapidFuzz product matching), HMAC webhook (Phase 3) | [core/](core/) |
| Assortment | Finds products bought together and turns them into bundles and shelf ideas. | FP-Growth (Apriori baseline) | [assortment_app/](assortment_app/) |
| Stock | Forecasts demand and builds the reorder list. | LightGBM (seasonal naive and ETS baselines) | [stock_app/](stock_app/) |
| Pricing | Shows margins and suggests prices within the owner's rules. | Log-log regression for price sensitivity | [pricing_app/](pricing_app/) |
| AI Assistant | Answers store questions in plain language. | LLM tool calling with Gemini/Groq over read-only data tools | [assistant_app/](assistant_app/) |

Method details: [docs/algorithms.md](docs/algorithms.md).

## Key features

### Parent platform (core)

- Login with access and refresh tokens
- Stores, branches and users
- App and feature switches per store
- Access by app and by branch
- Audit log of important actions
- Data Hub: upload CSV/Excel, map columns, run data checks, match product names, get an upload report
- Readiness check: shows if the store has enough data for each app
- POS webhook for live sales (signed with HMAC)
- Home page with key numbers and today's top actions from all apps

### Assortment

- Bought together: products often in the same bill
- Bundles with support and lift
- Recommendations: "customers also buy"
- Shelf suggestions: products to place near each other
- Branch comparison
- Seasonal view (for example Ramadan, Eid)

### Stock

- Demand forecast per product and branch
- Reorder list
- Stock-out alerts
- Dead stock

### Pricing

- Margin view per product, category and branch
- Cost change alerts
- Price sensitivity
- Price suggestions within the owner's rules
- Approval list and export of approved prices
- Never changes POS prices by itself

### AI Assistant

- Plain-language answers to store questions
- Explains changes (why sales or margins moved)
- Daily brief
- Alerts
- WhatsApp delivery (FYP-2)
- Numbers always come from our code, never from the model

## Architecture

Retailyst is a **modular monolith**:

- One backend (FastAPI).
- One frontend (React).
- One database (PostgreSQL on Neon).
- Code is organised by app, not by layer. Each app has its own folder.

### Request flow

```
Browser (React)
   |
   |  POST /api/v1/auth/login  {email, password}
   v
FastAPI returns a short JWT access token and a one-time refresh token (ADR 0018)
   |
   |  Every later request sends: Authorization: Bearer <access token>
   v
FastAPI (core/backend/main.py)
   |
   v
Access check
   store active -> app on -> feature on -> user has app -> user has branch
   |
   v
Core router or app router  (/api/v1/...)
   |
   v
PostgreSQL (Neon)
```

The store ID always comes from the logged-in user, never from the URL or body.

More detail: [docs/architecture.md](docs/architecture.md).

## Tech stack

| Area | Tools |
|------|-------|
| Backend | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, psycopg 3, PyJWT, argon2 |
| Frontend | React 19, TypeScript, Vite, Tailwind CSS 4, React Router, TanStack Query |
| Database | PostgreSQL on Neon (free plan) |
| Data and ML/AI | Now: pandas, openpyxl, RapidFuzz. Later: FP-Growth, ETS, LightGBM, log-log regression, Gemini and Groq |
| Testing | pytest, Vitest, Testing Library |
| Code quality | Ruff, ESLint, Prettier |
| CI | GitHub Actions |

Reasons for each choice: [docs/tech-stack.md](docs/tech-stack.md).

## Folder structure

```
retailyst/
  .github/workflows/       CI workflow
  .vscode/                 shared editor settings (hides generated folders)
  core/                    parent platform
    backend/               FastAPI entry (main.py), config, security, access, models, routers
      datahub/             Data Hub: reader, mapping, checks, loading, product matching
    frontend/              Vite root: login, layout, routing, admin, settings and data pages
    migrations/            Alembic database migrations (settings in pyproject.toml)
    scripts/               seed_super_admin.py
    docs/                  core docs
  assortment_app/          Assortment app
    backend/               app API routes (/api/v1/assortment)
    frontend/              app pages and routes
    docs/                  app docs
  stock_app/               Stock app (same layout)
  pricing_app/             Pricing app (same layout)
  assistant_app/           AI Assistant app (same layout)
  shared/
    backend/               Python helpers used by more than one app
    frontend/              shared UI components, API client, test setup
  docs/                    project documents
    decisions/             architecture decision records (ADRs)
  ml/                      data (git-ignored), notebooks, evaluation
  tools/                   helper scripts (demo data; POS simulator later)
  tests/                   backend tests (core/, fixtures/, app routes)
  requirements/            base.txt (runtime) and dev.txt (tests and lint)
  README.md, PROGRESS.md, INTEGRATIONS.md, CHANGELOG.md
  .env.example             template for .env
  pyproject.toml           Ruff, pytest and Alembic settings
  package.json             frontend packages, npm scripts and Prettier settings
  tsconfig.json            TypeScript settings and aliases
  vite.config.ts           frontend build, aliases and Vitest settings
  eslint.config.js         ESLint settings
```

Each child app folder ends with `_app`, so app folders are easy to tell apart from platform folders. Python package names cannot contain `-`, so we use `_`.

## Getting started (Windows)

All commands are for Windows PowerShell. Run them from the repo root.

### 1. Prerequisites

| Tool | Version | Check with |
|------|---------|------------|
| Python | 3.12 | `py -3.12 --version` |
| Node.js | 22.22 or newer (24 LTS recommended) | `node --version` |
| Git | any recent | `git --version` |
| Neon account | free | neon.tech |

### 2. Clone the repo

```powershell
git clone https://github.com/Mahnoorjaved-mj/retailyst.git
cd retailyst
```

### 3. Create the Python environment

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements/dev.txt
```

> **Tip:** If PowerShell says running scripts is disabled, run this once and try again:
>
> ```powershell
> Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
> ```

### 4. Install frontend packages

```powershell
npm install
```

### 5. Create the `.env` file

```powershell
Copy-Item .env.example .env
```

Open `.env` and fill in:

| Value | Where it comes from |
|-------|---------------------|
| `DATABASE_URL` | Neon, main branch. Steps: [INTEGRATIONS.md](INTEGRATIONS.md#neon-postgresql) |
| `TEST_DATABASE_URL` | Neon, a separate `test` branch. Tests delete all its data. |
| `JWT_SECRET` | A long random string (command below) |
| `SUPER_ADMIN_EMAIL` | Your login email for the first super admin |
| `SUPER_ADMIN_PASSWORD` | Your login password, 8 or more characters |

Make a `JWT_SECRET`:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

### 6. Create the database tables

```powershell
alembic upgrade head
```

### 7. Create the first super admin

```powershell
python -m core.scripts.seed_super_admin
```

It is safe to run again. It does nothing if the user already exists.

### 8. Run the backend

```powershell
uvicorn core.backend.main:app --reload
```

- API: http://localhost:8000
- API docs: http://localhost:8000/docs

### 9. Run the frontend (second terminal)

Open a second PowerShell window in the repo root. You do not need to activate the venv for npm.

```powershell
npm run dev
```

### 10. Log in

Open http://localhost:5173 and log in with `SUPER_ADMIN_EMAIL` and `SUPER_ADMIN_PASSWORD`.

### 11. Try it with demo data

1. As Super Admin: **Admin > Stores > Create store**, then on the store's **Store Admin** tab invite a Store Admin.
2. Without SMTP settings the invite link is printed in the backend terminal. Open it and set a password.
3. As Store Admin: **Settings > Branches**, add `BR01`, `BR02` and `BR03`.
4. Make the demo files: `python tools/make_demo_data.py` (written to `ml/data/demo/`).
5. **Data > Upload data**: upload `products.csv`, then `sales.csv`, then `stock.csv`. Check the report, the readiness page and product matching.

Details: [tools/README.md](tools/README.md#try-the-demo-data).

Full guide and troubleshooting: [docs/setup.md](docs/setup.md).

## Environment variables

All values live in `.env` at the repo root. Never commit `.env`.

| Name | What it is | Example | Required |
|------|------------|---------|----------|
| `ENV` | Run mode: `development`, `test` or `production` | `development` | No (default `development`) |
| `DATABASE_URL` | Main Neon PostgreSQL connection string | `postgresql+psycopg://USER:PASSWORD@HOST.neon.tech/retailyst?sslmode=require` | Yes |
| `TEST_DATABASE_URL` | Separate test database. Tests delete all its data. | `postgresql+psycopg://USER:PASSWORD@TEST-HOST.neon.tech/retailyst?sslmode=require` | For tests |
| `JWT_SECRET` | Secret key used to sign login tokens | a long random string | Yes |
| `JWT_ACCESS_MINUTES` | Access token life in minutes | `15` | No (default `15`) |
| `JWT_REFRESH_DAYS` | Refresh token life in days | `7` | No (default `7`) |
| `REFRESH_REUSE_GRACE_SECONDS` | A refresh token used again within this time (two tabs) is refused but does not log the user out everywhere | `10` | No (default `10`) |
| `LOGIN_MAX_FAILED_PER_EMAIL` | Failed logins per email before a wait (429) | `5` | No (default `5`) |
| `LOGIN_MAX_FAILED_PER_IP` | Failed logins per IP address before a wait (429) | `30` | No (default `30`) |
| `LOGIN_WINDOW_MINUTES` | Time window for the two login limits | `15` | No (default `15`) |
| `UPLOAD_FILE_KEEP_DAYS` | Days the file of a failed upload is kept for **Retry** | `7` | No (default `7`) |
| `CORS_ORIGINS` | Frontend addresses allowed to call the API, comma separated | `http://localhost:5173,http://127.0.0.1:5173` | No (default `http://localhost:5173`) |
| `SUPER_ADMIN_EMAIL` | Email of the first super admin | `admin@example.com` | For the seed script |
| `SUPER_ADMIN_PASSWORD` | Password of the first super admin (8+ characters) | `change-me-strong-password` | For the seed script |
| `FRONTEND_URL` | Start of the links in invite and reset emails | `http://localhost:5173` | No (default `http://localhost:5173`) |
| `SMTP_HOST` | Email server. Leave empty to print emails in the backend terminal | `smtp.gmail.com` | No |
| `SMTP_PORT` | Email server port | `587` | No (default `587`) |
| `SMTP_USER` | Email login | your Gmail address | No |
| `SMTP_PASSWORD` | Email password (Gmail: an app password) | 16-character app password | No |
| `SMTP_FROM` | Sender shown in emails | `Retailyst <no-reply@example.com>` | No |
| `WEBHOOK_SIGNING_SECRET` | Master secret for POS webhook keys. Empty = webhook off | a long random string | For the webhook |
| `WEBHOOK_MAX_AGE_SECONDS` | How old a signed webhook request may be | `300` | No (default `300`) |
| `LLM_PROVIDER` | AI Assistant provider tried first: `gemini` or `groq` | `gemini` | No (default `gemini`) |
| `GEMINI_API_KEY` | Free Gemini key from Google AI Studio | `AIza...` | For the AI Assistant (this or Groq) |
| `GEMINI_MODEL` | Gemini model with function calling | `gemini-2.5-flash` | No (default `gemini-2.5-flash`) |
| `GROQ_API_KEY` | Free Groq key from the Groq console | `gsk_...` | For the AI Assistant (this or Gemini) |
| `GROQ_MODEL` | Groq model with tool use | `llama-3.3-70b-versatile` | No (default `llama-3.3-70b-versatile`) |
| `LLM_TIMEOUT_SECONDS` | Seconds before a provider counts as timed out (then the other one is tried once) | `30` | No (default `30`) |
| `ASSISTANT_MONTHLY_QUESTIONS` | Answered AI questions per store per month | `300` | No (default `300`) |
| `VITE_API_URL` | Backend address used by the frontend | `http://localhost:8000` | No (default `http://localhost:8000`) |

Where each value comes from: [INTEGRATIONS.md](INTEGRATIONS.md).

## Running tests and checks

Run these from the repo root before you open a pull request.

### Backend (venv active)

| Check | Command |
|-------|---------|
| Tests | `pytest` |
| Lint | `ruff check .` |
| Format check | `ruff format --check .` |

`pytest` needs `TEST_DATABASE_URL` in `.env`. **Tests delete all data in that database.** Never use the main database for it.

### Frontend

| Check | Command |
|-------|---------|
| Lint (ESLint) | `npm run lint` |
| Format check (Prettier) | `npm run format:check` |
| Tests (Vitest) | `npm test` |
| Type check | `npm run typecheck` |
| Build | `npm run build` |

### CI

GitHub Actions runs the same checks on every pull request and on every push to `main`. The backend tests in CI use a Postgres 16 container, not Neon. See [.github/workflows/ci.yml](.github/workflows/ci.yml).

## Documentation

| Document | What it covers |
|----------|----------------|
| [docs/README.md](docs/README.md) | Index of all project docs |
| [core/docs/README.md](core/docs/README.md) | Parent platform (core) |
| [core/docs/pos-webhook.md](core/docs/pos-webhook.md) | How a store connects its POS (webhook guide) |
| [assortment_app/docs/README.md](assortment_app/docs/README.md) | Assortment app |
| [stock_app/docs/README.md](stock_app/docs/README.md) | Stock app |
| [pricing_app/docs/README.md](pricing_app/docs/README.md) | Pricing app |
| [assistant_app/docs/README.md](assistant_app/docs/README.md) | AI Assistant app |
| [docs/algorithms.md](docs/algorithms.md) | Methods used by each app |
| [docs/decisions/](docs/decisions/README.md) | Architecture decision records |
| [PROGRESS.md](PROGRESS.md) | What is done and what is next |
| [INTEGRATIONS.md](INTEGRATIONS.md) | External services and how to set them up |
| [CHANGELOG.md](CHANGELOG.md) | What changed in each phase |

## Documentation (PDF)

Readable PDFs built from the Markdown docs (`python tools/build_docs_pdf.py`, updated at the end of every phase):

| PDF | Contents |
|-----|----------|
| [Retailyst-FYP1-Report.pdf](docs/pdf/Retailyst-FYP1-Report.pdf) | FYP-1 report material: summary, implementation, results, testing, screenshots, demo script, FYP-2 plan |
| [Retailyst-Project.pdf](docs/pdf/Retailyst-Project.pdf) | README, overview, architecture, setup, conventions, database, algorithms, roadmap, progress, integrations, changelog, decision records |
| [Retailyst-Core-Platform.pdf](docs/pdf/Retailyst-Core-Platform.pdf) | Core platform docs and POS webhook guide |
| [Retailyst-Assortment.pdf](docs/pdf/Retailyst-Assortment.pdf) | Assortment app |
| [Retailyst-Stock.pdf](docs/pdf/Retailyst-Stock.pdf) | Stock app |
| [Retailyst-Pricing.pdf](docs/pdf/Retailyst-Pricing.pdf) | Pricing app |
| [Retailyst-AI-Assistant.pdf](docs/pdf/Retailyst-AI-Assistant.pdf) | AI Assistant app |
| [Retailyst-Integration-Guide.pdf](docs/pdf/Retailyst-Integration-Guide.pdf) | Everything that must be set up by hand |
| [Retailyst-Phase-Reports.pdf](docs/pdf/Retailyst-Phase-Reports.pdf) | Phase reports |

## Roadmap and status

### FYP-1

| Phase | Dates | Goal | Status |
|-------|-------|------|--------|
| 1 – Setup | 6–13 Dec 2026 | Repo structure, docs, FastAPI skeleton, core tables, login, CI, React login and layout | Done |
| 2 – Platform + Data Hub | 14–27 Dec 2026 | Stores, branches, users, app and feature switches, user access, CSV/Excel upload with checks and name matching | Done |
| 3 – Assortment + webhook | 28 Dec 2026 – 10 Jan 2027 | Assortment app (FP-Growth), POS webhook with HMAC, POS simulator, scheduled reruns | Done |
| 4 – Stock | 11–24 Jan 2027 | Demand forecast, reorder list, stock-out alerts, dead stock | Done |
| 5 – Pricing + AI Assistant basic | 25–31 Jan 2027 | Margin view, cost alerts, price sensitivity, basic assistant with tool calling | Done |
| FYP-1 report and evaluation | 1–12 Feb 2027 | Report, metrics for each app, demo | In progress |

### FYP-2 (Feb–Jul 2027)

| Work | Goal | Status |
|------|------|--------|
| AI explain and daily brief | Assistant explains changes and sends a daily summary | Planned |
| WhatsApp | Daily brief and alerts on WhatsApp | Planned |
| Testing | More tests, load checks, bug fixes | Planned |
| Pilot | Run with a real store | Planned |
| Thesis | Final write-up | Planned |
| Deployment | Free hosting, July 2027 | Planned |

Details: [docs/roadmap.md](docs/roadmap.md).

## Screenshots

Demo store "Al-Noor Mart" with 6 months of demo data. All screens: [docs/fyp1/screenshots.md](docs/fyp1/screenshots.md) (made with `python tools/screenshots.py`).

| Home | Stock: reorder list |
|------|---------------------|
| ![Home page with key numbers and top actions](docs/screenshots/01-home.png) | ![Stock reorder list with reasons](docs/screenshots/09-stock-reorder.png) |
| **Stock: forecast** | **Pricing: price suggestions** |
| ![Stock forecast with low-high band](docs/screenshots/10-stock-forecast.png) | ![Pricing suggestions inside the owner's rules](docs/screenshots/14-pricing-suggestions.png) |
| **Assortment: bought together** | **AI Assistant** |
| ![Assortment bought together](docs/screenshots/06-assortment-bought-together.png) | ![AI Assistant chat](docs/screenshots/15-assistant.png) |

## How we work

- One branch per task, made from `main` (for example `feature/stock-forecast`).
- Open a pull request. At least one teammate reviews it.
- No direct push to `main`.
- CI must pass before merge.
- Folder ownership:
  - Each app team edits only its own folder (`assortment_app/`, `stock_app/`, `pricing_app/`, `assistant_app/`).
  - Changes to `core/` and `shared/` need a review from a teammate.

Full rules: [docs/conventions.md](docs/conventions.md).

## Team

| Name | Student ID |
|------|------------|
| Mahnoor Javed | SP23-BSCS-0017 |
| Sonia | FA23-BSCS-0010 |
| Sakina Misbah Shaikh | FA23-BSCS-0042 |

**Supervisor:** Sir Abdul Ghafoor

Department of Computer Science, Muhammad Ali Jinnah University, Karachi.

## License

Academic project. All rights reserved by the team. Not for commercial use without permission.
