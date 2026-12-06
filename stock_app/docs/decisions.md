# Stock Decisions

Purpose: Record choices made for the Stock app, with the date and the reason.

Project-wide decisions are in [docs/decisions](../../docs/decisions/README.md). The main forecasting choices are in ADR [0016](../../docs/decisions/0016-stock-forecasting.md).

| Date | Decision | Reason |
|------|----------|--------|
| 2026-12-06 | LightGBM is the main forecast model. Seasonal naive and ETS are baselines. | LightGBM handles many products and extra features (calendar, price) well. Baselines show whether the model really helps. |
| 2026-12-06 | Measure forecasts with WAPE. | WAPE works with slow-moving products that have many zero-sales days, unlike MAPE. |
| 2026-12-06 | Forecast per product and per branch. | Each branch reorders on its own and sells differently. |
| 2026-12-06 | Reorder quantity = forecast over delivery time + safety stock − stock on hand. | Simple, explainable rule that store staff can check by hand. |
| 2026-12-06 | The app suggests orders; it never places orders automatically. | The store owner stays in control. |
| 2026-12-07 | Pick the model per product and branch by the lowest WAPE on the last 4 weeks (ties go to the simpler model). | No single model wins everywhere: on the demo data ETS and LightGBM are close, and the naive forecast wins for some items. |
| 2026-12-07 | Forecast 30 days ahead, daily, with a recursive LightGBM (one model for all horizons). | One model is lighter on a laptop than one model per horizon; 30 days covers 7, 14 and 30-day views. |
| 2026-12-07 | Band: LightGBM quantile models 0.1 and 0.9; for the baselines, forecast ± 1.28 × spread of their backtest errors. | An 80% range in plain words ("likely between"); measured 87.2% on the demo data. |
| 2026-12-07 | Less than 8 weeks of history = "Low confidence"; less than 4 weeks of store data = "Not enough data". | Backtests need 4 hidden weeks plus 4 weeks to learn from. |
| 2026-12-07 | Safety stock = safety days × average daily forecast (next 7 days, or the delivery time if longer); defaults 3 delivery days and 2 safety days; most specific setting wins (product > category > store). | Days of sales are easier for shop owners than service levels; most shops order every few days. |
| 2026-12-07 | Stock on hand = latest stock count minus net sales after the count day, never below 0. | Stock counts are uploaded now and then; sales arrive every day. |
| 2026-12-07 | Dead stock = stock > 0 and no sale for 60 days, counted from the last day with sales. A fixed rule for now (not in order settings). | Simple and explainable; counting from the data end keeps old demo data meaningful. |
| 2026-12-07 | Fast and slow from units per day in the last 28 days: top 20% fast, bottom 30% slow. Read live from sales, not saved. | One small query; always up to date. |
| 2026-12-07 | Keep only the latest run's forecasts and reorder items, and the last 3 runs; run nightly at 21:00 UTC for stale stores. | Neon free plan storage (ADR 0016); nights are quiet for shops in Pakistan. |

## Open questions

| Question | When |
|----------|------|
| Should dead-stock days become a store setting? | After the pilot |
| Use supplier-level delivery times when supplier data exists? | After the pilot |
| Add holidays and Ramadan as features once a full year of data exists? | When a store has 12+ months |
