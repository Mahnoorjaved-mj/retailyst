# FYP-1 project summary

Purpose: a short summary of Retailyst for the FYP-1 report: the problem, the solution, the users, the four apps, the tech stack and what FYP-1 delivered.

Retailyst is a Final Year Project at Muhammad Ali Jinnah University (MAJU), Karachi. Team: Mahnoor Javed, Sonia and Sakina Misbah Shaikh. Supervisor: Sir Abdul Ghafoor (source: `README.md`).

## The problem

Source: `docs/overview.md`, `README.md`.

- Retail stores record every sale in their POS (point of sale) system, but most of them never use this data.
- What to stock, what to reorder and what price to set are decided by feel.
- Medium-size stores (1 to 20 branches: supermarkets, pharmacy chains, bakery chains) cannot afford a data analyst or large business software.

Retailyst is built for stores in Pakistan: prices in PKR, the `Asia/Karachi` time zone, one 18% GST rate for prices with tax, and AI Assistant answers in Urdu or English (sources: `docs/database.md`, ADR 0017, ADR 0019).

## The solution

Retailyst is a multi-tenant SaaS platform that works as a data analyst for the store (`docs/overview.md`):

- One parent platform (`core/`) and four child apps. All apps use the same store data.
- The store uploads its data once (CSV or Excel), or its POS sends each sale live through a signed webhook. Every app uses this data.
- Many stores share one system. Each store sees only its own data. The store ID always comes from the logged-in user, never from the request.
- Each app and feature can be turned on or off per store.
- The system suggests. The owner decides. Nothing changes in the POS automatically.
- Free tools only until deployment in July 2027 (ADR 0004).

## Users and roles

Source: `docs/overview.md`, ADR 0010, `docs/database.md`.

| Role        | Who                         | What they do                                                                                             |
| ----------- | --------------------------- | -------------------------------------------------------------------------------------------------------- |
| Super Admin | Our team                    | Creates and suspends stores, turns apps and features on or off, invites the first Store Admin. No store. |
| Store Admin | The owner or manager        | Manages branches, users, user access and settings of one store. Opens every app and branch of the store. |
| Staff       | Branch or category managers | Uses only the apps and branches given to them. Three extra rights: upload, approve prices, WhatsApp.     |

## The four apps

Source: `README.md`, each app's `docs/README.md`, `docs/algorithms.md`.

| App          | What it does                                                                                                   | Main method                                                                       |
| ------------ | -------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------- |
| Assortment   | Finds products bought together: rules, recommendations, bundles, shelf suggestions, branch and seasonal views. | FP-Growth (Apriori baseline)                                                      |
| Stock        | Forecasts daily sales per product and branch for 30 days; reorder list, stock-out alerts, dead stock.          | Seasonal naive, ETS and LightGBM; the best model is picked per product and branch |
| Pricing      | Margins, cost change alerts, price sensitivity and price suggestions inside the owner's rules.                 | Log-log regression (OLS)                                                          |
| AI Assistant | Answers store questions in plain language (English or Urdu), with every number from our own code.              | LLM tool calling (Gemini, Groq fallback) over 13 read-only tools                  |

The parent platform gives login, stores, branches, users, app and feature switches, the audit log, the Data Hub (upload, checks, product name matching), the POS webhook, the scheduler and a home page with today's top actions from all apps.

## Tech stack

Source: `docs/tech-stack.md`, `requirements/base.txt`, `package.json`.

| Area         | Tools                                                                              |
| ------------ | ---------------------------------------------------------------------------------- |
| Backend      | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, psycopg 3, PyJWT, argon2 |
| Frontend     | React 19, TypeScript, Vite, Tailwind CSS 4, React Router, TanStack Query           |
| Database     | PostgreSQL on Neon (free plan)                                                     |
| Data and ML  | pandas, openpyxl, RapidFuzz, mlxtend, statsmodels, LightGBM                        |
| AI           | Gemini API and Groq API (free keys), plain REST with httpx                         |
| Jobs         | APScheduler inside the API process                                                 |
| Testing      | pytest, Vitest, Testing Library                                                    |
| Code quality | Ruff, ESLint, Prettier                                                             |
| CI           | GitHub Actions                                                                     |

## What FYP-1 delivered

Sources: `PROGRESS.md`, `CHANGELOG.md`, `docs/database.md`, each app's `docs/criteria.md` and `docs/results.md`.

| Phase                        | Delivered                                                                                                                                                      |
| ---------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1 – Setup                    | Repo structure, FastAPI skeleton, core tables, login with JWT, React login and layout, CI, docs system                                                         |
| 2 – Platform and Data Hub    | Stores, branches, users, invites, app and feature switches, access by app and branch, CSV/Excel upload with row checks, product name matching, readiness check |
| 3 – Assortment and webhook   | POS webhook with HMAC signatures, POS simulator, stale flags and scheduler, the Assortment app with 7 screens and its evaluation                               |
| 4 – Stock                    | Three forecast models with per-item model choice, reorder list, stock-out alerts, dead stock, fast and slow items, nightly job                                 |
| 5 – Pricing and AI Assistant | Margins, cost alerts, elasticity, price suggestions with owner rules and export; AI Assistant web chat with 13 read-only tools; home page                      |
| 6 – Security fixes           | Refresh token rotation with reuse detection, real logout, login rate limit, upload **Retry** after a restart, route access test (ADR 0018)                     |

In numbers:

- 11 database migrations (`0001`–`0011`) and 19 architecture decision records (`docs/decisions/`).
- 257 backend tests and 37 frontend tests (counted on 7 Dec 2026; see [testing.md](testing.md)).
- Evaluation results on the demo data (see [results.md](results.md)):
  - Assortment: HitRate@5 0.228 with FP-Growth rules vs 0.170 for the most-popular baseline (`assortment_app/docs/results.md`).
  - Stock: LightGBM WAPE 19.1% lower than seasonal naive; target 10% (`stock_app/docs/results.md`).
  - Pricing: 0 rule breaks in 10,323 suggestions (`pricing_app/docs/results.md`).
  - AI Assistant: not run yet, because there are no API keys (`assistant_app/docs/results.md`).

All results come from synthetic demo data, so they are optimistic. The public datasets were not downloaded. Details and limits: [results.md](results.md). What comes next: [fyp2-plan.md](fyp2-plan.md).
