# Assortment Decisions

Purpose: Record choices made for the Assortment app, with the date and the reason.

Project-wide decisions are in [docs/decisions](../../../docs/decisions/README.md).

| Date | Decision | Reason |
|------|----------|--------|
| 2026-12-06 | The existing Assortment dashboard (FastAPI + React + PostgreSQL, FP-Growth) will be moved into `apps/assortment/` in Phase 3. | Reuses working code and saves time. It must be changed to use core login, store ID from the token and shared components. |
| 2026-12-06 | FP-Growth is the main method. Apriori is the baseline. | FP-Growth is faster on many bills. Apriori is simple and well known, so it is a fair comparison. |
| 2026-12-06 | Compare recommendations against a most-popular-items baseline using HitRate@5. | Shows that the app gives better suggestions than simply listing best sellers. |
| 2026-12-06 | Results are calculated per store and can be filtered by branch. | Buying patterns differ by branch; stores must never see each other's data. |
| 2026-12-06 | Phase 1 has only a placeholder page and a `/ping` route. | The app is built in Phase 3. |

## Open questions

| Question | When |
|----------|------|
| Minimum support and confidence values | To be decided in Phase 3 |
| Run analysis on demand or on a schedule | To be decided in Phase 3 |
| How to define seasons and events | To be decided in Phase 3 |
