# Stock Decisions

Purpose: Record choices made for the Stock app, with the date and the reason.

Project-wide decisions are in [docs/decisions](../../../docs/decisions/README.md).

| Date | Decision | Reason |
|------|----------|--------|
| 2026-12-06 | LightGBM is the main forecast model. Seasonal naive and ETS are baselines. | LightGBM handles many products and extra features (calendar, price) well. Baselines show whether the model really helps. |
| 2026-12-06 | Measure forecasts with WAPE. | WAPE works with slow-moving products that have many zero-sales days, unlike MAPE. |
| 2026-12-06 | Forecast per product and per branch. | Each branch reorders on its own and sells differently. |
| 2026-12-06 | Reorder quantity = forecast over delivery time + safety stock − stock on hand. | Simple, explainable rule that store staff can check by hand. |
| 2026-12-06 | The app suggests orders; it never places orders automatically. | The store owner stays in control. |
| 2026-12-06 | Phase 1 has only a placeholder page and a `/ping` route. | The app is built in Phase 4. |

## Open questions

| Question | When |
|----------|------|
| Safety stock formula and service level | To be decided in Phase 4 |
| Forecast horizon (days ahead) | To be decided in Phase 4 |
| How stock on hand is provided (upload or POS) | To be decided in Phase 2 |
| Days without sales that count as dead stock | To be decided in Phase 4 |
