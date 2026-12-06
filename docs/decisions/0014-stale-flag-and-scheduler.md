# 0014 – Stale flag and scheduler for reruns

Date: 2026-12-07
Status: Accepted

## Context

New sales arrive by file upload and by the POS webhook. The Assortment results (rules, bundles) are saved per run, so they get out of date. Mining takes seconds to a minute, so we cannot rerun it on every sale. We have no Redis, no Celery and no separate worker, and we do not host anything until July 2027.

## Decision

- Table **`store_app_state`** (store_id, app_key, stale, stale_since, stale_reason, last_run_at).
- A sales upload that loads rows, and the POS webhook when it saves bills, call `mark_stale()`: the store's sales-based apps (now only `assortment`) become stale. The first stale time is kept.
- **APScheduler** (`BackgroundScheduler`) runs inside the FastAPI process (`core/backend/jobs/scheduler.py`, started in the app's lifespan):
  - every **15 minutes**: for each active store that is stale and has the Assortment app on, start one automatic run (last 90 days, all branches, mode "All");
  - every **minute**: load POS webhook events that are still waiting (safety net, ADR 0013).
- A run marks the app fresh only if no new sales arrived after the run started.
- **One run at a time per store**: a queued or running run (younger than 30 minutes) blocks a new one (409 "already running"). A run stuck for 30 minutes no longer blocks.
- Users can also click **Run analysis now**.
- The scheduler is off when `ENV=test` or `SCHEDULER_ENABLED=false`.

## Why

- Free and simple: no extra service, works the same on a laptop and on a free host.
- A flag instead of a queue keeps work bounded: many sales in 15 minutes still cause one run.

## Consequences

- Run the API with **one worker process**. With more workers, each runs the jobs (to be handled before deployment, e.g. a database lock).
- Results can be up to about 15 minutes behind live sales. The overview page shows "New sales since the last run".
- Stock and Pricing (Phases 4 and 5) add their app keys to `SALES_APPS` in `core/backend/app_state.py`.
