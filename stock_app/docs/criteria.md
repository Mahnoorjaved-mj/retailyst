# Stock Criteria

Purpose: Define when the Stock app is done and how we measure it.

## Phase 1 – Done when

- [ ] `GET /api/v1/stock/ping` returns `{app: "stock", status: "ok"}` for a logged-in user.
- [ ] The same route returns 401 without a token.
- [ ] A placeholder page is reachable from the main layout.

## Phase 4 – Done when

- [ ] Seasonal naive, ETS and LightGBM forecasts run per product and branch.
- [ ] WAPE is reported for all three on the same held-out period.
- [ ] Reorder list shows quantity per product and branch with the formula inputs.
- [ ] Stock-out alerts and dead stock lists are shown.
- [ ] The store ID comes from the token; branch access is respected.
- [ ] The app is hidden when it is turned off for a store.
- [ ] Tests cover the reorder formula with known numbers.

## Evaluation targets

| Metric | Target | How measured |
|--------|--------|--------------|
| WAPE (LightGBM) | At least 10% lower than seasonal naive | Time-based split: train on older data, test on the last weeks. WAPE = sum of absolute errors / sum of actual sales. |
| WAPE (ETS) | Reported | Same split as above. |
| Reorder formula | Matches hand calculation | Unit tests with fixed inputs. |
| Cross-store leaks | 0 | Tests with two stores. |
