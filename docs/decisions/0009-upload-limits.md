# 0009 – Upload limits

Date: 2026-12-06
Status: Accepted

## Context

Stores upload POS exports (CSV or Excel) to the Data Hub. The database is Neon on the free plan, so storage is small. Uploads run inside the API process (no worker, no Redis). A very big file could fill the database or block the server for a long time.

## Decision

| Limit | Value | Where |
|-------|-------|-------|
| File types | `.csv` and `.xlsx` | `core/backend/datahub/limits.py` |
| File size | 20 MB | same |
| Rows per file | 200,000 | same |
| Rejected rows kept per upload | 20,000 (counts are always exact) | same |
| Insert batch size | 2,000 rows (5,000 for bill lines) | same / `load.py` |

- Processing runs in the background (FastAPI `BackgroundTasks`). The page polls the upload status.
- Big tables (`bills`, `bill_lines`, `stock_levels`, `cost_history`, `upload_errors`) use `bigint` keys instead of UUIDs to save space.
- A file over the row limit fails with a clear message: split it, for example one file per month.

## Why

- 90 days of sales for a 3-branch store is about 120,000 rows and about 35 MB in the database (demo data). The limits keep one file well inside the free plan.
- Background processing keeps the upload request fast; the user sees progress.
- Bigint keys are half the size of UUIDs, and these tables have the most rows.

## Consequences

- A store with more history uploads several files. Duplicate bills across files are skipped, so overlaps are safe.
- A fresh 120,000-row sales file takes about 40 seconds on a local database (more on Neon). This is fine for V1. A faster path (PostgreSQL `COPY`) can be added later if needed.
- If the server restarts during processing, the upload stays in `processing`. Delete it and upload again. To be improved before deployment.
