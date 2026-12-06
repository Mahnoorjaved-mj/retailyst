# Stock Criteria

Purpose: Define when the Stock app is done and how we measure it.

## Phase 1 – Done when

- [x] `GET /api/v1/stock/ping` returns `{app: "stock", status: "ok"}` for a logged-in user.
- [x] The same route returns 401 without a token.
- [x] A placeholder page is reachable from the main layout (replaced by the real app in Phase 4).

## Phase 4 – Done when

- [x] Migration `0008` adds `order_settings`, `forecast_runs`, `forecasts`, `reorder_items`, `stock_alerts`.
- [x] Daily series per product and branch: refunds subtract, missing days are 0 (tested).
- [x] Seasonal naive, ETS and LightGBM forecasts run per product and branch; the model with the lowest backtest WAPE (last 4 weeks) is picked per product and branch (tested).
- [x] Low and high values (LightGBM quantiles 0.1 and 0.9; past errors for the baselines); "low confidence" with less than 8 weeks of history (tested).
- [x] WAPE, MAE, RMSE and MASE are reported for all three on the same held-out weeks (`ml/eval/stock_eval.py`, [results.md](results.md)).
- [x] Reorder list per product and branch with the formula inputs and a reason in plain words; worked example 60 a day, 3 days, safety 120, stock 120 → 180 (unit test); never below 0 (unit test).
- [x] Stock-out alerts and dead stock (with money stuck) are shown; rules tested.
- [x] Fast and slow items (top 20% / bottom 30%).
- [x] Order settings: product > category > store > defaults (3 days, 2 safety days); only a Store Admin can change them.
- [x] One run at a time per store (409); nightly job reruns only stale stores with the app on (tested).
- [x] Storage caps: only the latest run's forecasts and reorder items, and the last 3 runs (tested).
- [x] The store ID comes from the token; branch access is respected; another store's data is never returned (tested).
- [x] Every feature switch turned off gives 403 on its routes (tested); the tab is hidden in the app.
- [x] Read-only AI Assistant tools with the same access checks (tested).
- [x] Screens: Overview, Forecast, Reorder list, Alerts, Dead stock, Fast and slow, Order settings, with loading, empty, not-enough-data and error states. Vitest: Overview and Reorder list.

## Evaluation targets

| Metric | Target | Result (demo data, 6 Dec 2026) | How measured |
|--------|--------|--------------------------------|--------------|
| WAPE (LightGBM) | At least 10% lower than seasonal naive | 56.8% vs 70.2%: **19.1% lower – met** | Rolling origin: last 8 weeks, 4 origins × 14 days. WAPE = sum of absolute errors / sum of actual sales |
| WAPE (ETS) | Reported | 56.4% (slightly better than LightGBM on this data) | Same split |
| MASE | Reported | naive 1.013, ETS 0.813, LightGBM 0.819 | Scale = one-week-back error on the training days |
| LightGBM band | About 80% of real values inside | 87.2% | Same split |
| Reorder formula | Matches hand calculation | 180 = 180 | Unit test `test_reorder_worked_example` |
| Cross-store leaks | 0 | 0 | `test_other_store_never_sees_these_results` |

App run on the same demo data (`run_forecast`, the code a real run uses, without the database; 7 Dec 2026): 900 series, backtest on the last 4 weeks: WAPE naive 71.7%, ETS 55.7%, LightGBM 55.9%, chosen per item 51.2% (picked 350 × naive, 298 × ETS, 252 × LightGBM), 135 s on the team laptop. The "chosen" number is optimistic, because each item's model is picked and scored on the same 4 weeks; the table above is the fair comparison. The average of per-item WAPE is 121.6%, because slow items with few sales have huge relative errors; the app therefore shows the pooled WAPE.

The M5 dataset was not on this PC, so the numbers above are from the demo data (900 product-branch series, 182 days). Steps to run on M5 are in `ml/README.md`.
