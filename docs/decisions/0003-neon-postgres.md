# 0003 – Neon PostgreSQL

Date: 2026-12-06
Status: Accepted

## Context

We need a relational database that every team member can use from their own laptop, with a separate copy for tests. We want no local database install and no cost.

## Decision

Use PostgreSQL hosted on Neon, free plan.

- Main branch for development (`DATABASE_URL`).
- A separate `test` branch for tests (`TEST_DATABASE_URL`).
- CI uses its own `postgres:16` service container instead of Neon.

## Why

- Real PostgreSQL: JSONB, UUIDs, constraints, same as production.
- Free plan is enough for an FYP.
- Branches give a clean test database in one click.
- Nothing to install on Windows.
- Other options (local PostgreSQL install, SQLite) were harder to share or behave differently from production.

## Consequences

- Connections need `sslmode=require`.
- Compute sleeps after 5 minutes idle. The first request after sleep is slow. The engine uses `pool_pre_ping`.
- Storage on the free plan is limited. We must keep large raw data in `ml/data/` (git-ignored), not in Neon.
- Setup steps are in [INTEGRATIONS.md](../../INTEGRATIONS.md#neon-postgresql).
