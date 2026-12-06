# Assortment Decisions

Purpose: Record choices made for the Assortment app, with the date and the reason.

| Date | Decision | Reason |
|------|----------|--------|
| 2026-12-06 | FP-Growth (mlxtend) is the main method; Apriori is the baseline. | FP-Growth is faster on large data; Apriori is the classic method to compare with. |
| 2026-12-07 | Build from scratch: the old Assortment dashboard path was not given. | No code to reuse. Login, stores, uploads and audit come from core anyway. |
| 2026-12-07 | Rules are computed from FP-Growth item sets with our own small function, not `mlxtend.association_rules`. | Simple, tested on hand-made data, and not tied to mlxtend API changes. |
| 2026-12-07 | One run mines at the "All" thresholds; Strong and Medium are filters when reading. | Switching modes is instant; one run per data change (ADR 0015). |
| 2026-12-07 | Fewer than 500 bills in the period: "not enough data". | Fewer bills give mostly chance patterns. |
| 2026-12-07 | Period counts back from the last day with sales, not from today. | Uploaded history (for example last year) still works. |
| 2026-12-07 | Refund bills and lines with quantity ≤ 0 are not in baskets. | Returned products were not "bought together". |
| 2026-12-07 | Bundle lift = support / product of single supports. | Shows how much more often the group is bought than by chance, also for 3 products. |
| 2026-12-07 | Shelf suggestions only for pairs in different categories, lift ≥ 1.2. | Same-category items already sit together. |
| 2026-12-07 | Branch comparison and seasonal view are computed from sales at read time for the chosen pairs. | No extra stored tables; numbers are always current for the run's period. |
| 2026-12-07 | Storage caps: 5,000 rules, 1,000 item sets, last 3 runs per store and branch. | Neon free plan. See ADR 0015. |
| 2026-12-07 | Automatic reruns every 15 minutes when data is stale; one run at a time per store. | See ADR 0014. |
