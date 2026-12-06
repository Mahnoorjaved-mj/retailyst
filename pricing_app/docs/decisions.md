# Pricing Decisions

Purpose: Record choices made for the Pricing app, with the date and the reason.

Project-wide decisions are in [docs/decisions](../../../docs/decisions/README.md).

| Date | Decision | Reason |
|------|----------|--------|
| 2026-12-06 | Never change POS prices automatically. All suggestions need owner approval and are exported by hand. | Prices affect customers and profit directly. The owner must stay in control, and a wrong automatic change is costly. |
| 2026-12-06 | Use log-log regression for price sensitivity. | Simple and explainable: the slope is the elasticity. Works with the limited price changes small stores have. |
| 2026-12-06 | Every suggestion must follow the owner's rules (e.g. minimum margin, maximum change). | Owners trust suggestions only if they respect their limits. |
| 2026-12-06 | Report R² on held-out data. | Shows honestly how well the model explains sales. |
| 2026-12-06 | Phase 1 has only a placeholder page and a `/ping` route. | The app is built in Phase 5. |

## Open questions

| Question | When |
|----------|------|
| Exact list of owner rules | To be decided in Phase 5 |
| Elasticity per product or per category when data is thin | To be decided in Phase 5 |
| Export file format for POS | To be decided in Phase 5 |
