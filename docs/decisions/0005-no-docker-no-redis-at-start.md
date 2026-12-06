# 0005 – No Docker and no Redis at the start

Date: 2026-12-06
Status: Accepted

## Context

Docker and Redis are common in web projects. The team works on Windows laptops. Docker Desktop is heavy on Windows and adds setup problems. Redis is often used for caching and background jobs.

## Decision

Do not use Docker or Redis at the start. Run the backend with `uvicorn` and the frontend with `npm run dev` directly on Windows.

## Why

- Faster setup: Python, Node.js and Git are enough.
- Fewer things that can break on student laptops.
- Our data size does not need a cache yet. PostgreSQL can store computed results.
- Background work (forecasts, reports) can run as simple scripts or in-process tasks at first.

## Consequences

- Setup steps must work on Windows PowerShell. See [setup.md](../setup.md).
- CI still uses a `postgres:16` service container, which GitHub Actions provides.
- We may revisit Docker before deployment (July 2027) and Redis if jobs become slow. That needs a new ADR.
