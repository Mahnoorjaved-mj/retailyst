# Pricing Decisions

Purpose: Record choices made for the Pricing app, with the date and the reason.

Project-wide decisions are in [docs/decisions](../../docs/decisions/README.md). The main Pricing choices are in ADR [0017](../../docs/decisions/0017-pricing-suggestions.md).

| Date | Decision | Reason |
|------|----------|--------|
| 2026-12-06 | Never change POS prices automatically. All suggestions need owner approval and are exported by hand. | Prices affect customers and profit directly. The owner must stay in control, and a wrong automatic change is costly. |
| 2026-12-06 | Use log-log regression for price sensitivity. | Simple and explainable: the slope is the elasticity. Works with the limited price changes small stores have. |
| 2026-12-06 | Every suggestion must follow the owner's rules (e.g. minimum margin, maximum change). | Owners trust suggestions only if they respect their limits. |
| 2026-12-06 | Report R² on held-out data. | Shows honestly how well the model explains sales. |
| 2026-12-07 | Owner rules: minimum margin (default 10%), max change (10%), optional max price per product, rounding (none, ends in 9, nearest 5, nearest 10). | The rules owners in the pilot area talk about; few enough to understand. |
| 2026-12-07 | Rules are applied in a fixed order (max change, min margin, max price, rounding). If no price meets all of them, there is no suggestion and the run counts a "rule conflict". | A suggestion that breaks a rule would lose the owner's trust. Products with a margin problem still show in Margins and Cost alerts. |
| 2026-12-07 | Rounding steps to the nearest rounded price inside the allowed range; it never breaks another rule. | "Ends in 9" must not push a price under the minimum margin or over the max price. |
| 2026-12-07 | One GST rate (18%, Pakistan sales tax) for all products when prices include tax. | Stores do not upload tax rates per product. Open question below. |
| 2026-12-07 | Elasticity is weekly, per product, for the whole store; 8+ weeks and 4+ price levels; otherwise the category median. | Daily data is too noisy; the median is not pulled by one odd product. |
| 2026-12-07 | Month dummies only with 56+ weeks of history. | With less than a year, a month dummy takes the place of a price step and the price effect gets lost: on the demo data the hold-out error was 7.96 pp with month dummies vs 5.09 pp without (see results.md). |
| 2026-12-07 | Promo flag = most of a week's units were sold with a line discount. | There is no promotion table; line discounts are the signal we have. |
| 2026-12-07 | Inelastic products (−1 ≤ b < 0) get +3%; b ≥ 0 gets no suggestion. | For inelastic demand the "best" price from the formula is infinite; a small step is safe and easy to undo. A positive slope is a data problem, not a reason to raise prices. |
| 2026-12-07 | Skip changes under 1%, and changes that lower expected profit unless the minimum margin needs them. | They are not worth the owner's time. |
| 2026-12-07 | Margins are computed on read (last 90 days), not saved. | Always current, no extra storage on the Neon free plan. |
| 2026-12-07 | `price_suggestions.run_id` is NULL-able with ON DELETE SET NULL. Old runs' new and rejected suggestions are deleted with the run; accepted and exported ones stay. | The record of what the owner approved and exported must not disappear when old runs are pruned. |
| 2026-12-07 | Accept, reject and export need the "can approve" permission (Store Admins always have it). Only Store Admins change rules. | Uses the existing permission from Phase 2. |
| 2026-12-07 | Export file: SKU, Product, Old price, New price (CSV and Excel). Exported prices are marked and cannot change. | Every POS can import a simple SKU and price list; marking avoids loading the same change twice. |
| 2026-12-07 | Cost alerts are checked in every run and every hour for all stores with the app on. | Product uploads do not mark sales apps stale, so cost increases would otherwise wait for new sales. |

## Open questions

| Question | Raised |
|----------|--------|
| Tax rate: one 18% GST for all products is a simplification. Some items have other rates or are exempt. Add a tax rate per category or product? | 2026-12-07 |
| The current price is the price sold most in the last 28 days. Should stores be able to upload their shelf price list instead? | 2026-12-07 |
| Pricing is store-wide. Do pilot stores use different prices per branch? | 2026-12-07 |
| Margin uses the current cost for the whole 90 days. Use the cost that was valid on each sale day instead? | 2026-12-07 |
