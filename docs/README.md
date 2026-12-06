# Retailyst Documentation

Purpose: Index of all project documents, with one line on what each one covers.

## Project documents (this folder)

| File | What it covers |
|------|----------------|
| [overview.md](overview.md) | The problem, the users and the five parts of the product. |
| [architecture.md](architecture.md) | Modular monolith, folder map and request flow. |
| [tech-stack.md](tech-stack.md) | Every tool and library we use, with one reason each. |
| [setup.md](setup.md) | Step-by-step setup on Windows and troubleshooting. |
| [conventions.md](conventions.md) | Folder ownership, naming, API style, Git and review rules. |
| [database.md](database.md) | Tables, columns and the list of migrations. |
| [algorithms.md](algorithms.md) | Methods used by each app (forecasting, basket analysis, etc.). |
| [roadmap.md](roadmap.md) | Phases, dates, goals and status. |
| [decisions/README.md](decisions/README.md) | Architecture decision records (ADRs) and template. |

## App documents

Each app keeps five files in its own `docs/` folder: README, decisions, criteria, api and integrations.

| App | Docs |
|-----|------|
| Core (parent platform) | [core/docs/README.md](../core/docs/README.md) |
| POS webhook guide (for stores) | [core/docs/pos-webhook.md](../core/docs/pos-webhook.md) |
| Assortment | [assortment_app/docs/README.md](../assortment_app/docs/README.md) |
| Stock | [stock_app/docs/README.md](../stock_app/docs/README.md) |
| Pricing | [pricing_app/docs/README.md](../pricing_app/docs/README.md) |
| AI Assistant | [assistant_app/docs/README.md](../assistant_app/docs/README.md) |

## Root files

| File | What it covers |
|------|----------------|
| [PROGRESS.md](../PROGRESS.md) | What is done and what is next, updated during each phase. |
| [INTEGRATIONS.md](../INTEGRATIONS.md) | Every external service, how to set it up, and its env vars. |
| [CHANGELOG.md](../CHANGELOG.md) | What was added or changed in each phase. |

## Keeping docs up to date

- Database change: update [database.md](database.md) in the same pull request.
- New external service or env var: update [INTEGRATIONS.md](../INTEGRATIONS.md) and `.env.example`.
- Big technical choice: add a new record in [decisions/](decisions/README.md).
- App-level choice: add a row to that app's `docs/decisions.md`.
- End of each phase: add an entry to [CHANGELOG.md](../CHANGELOG.md).
