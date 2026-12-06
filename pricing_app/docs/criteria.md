# Pricing Criteria

Purpose: Define when the Pricing app is done and how we measure it.

## Phase 1 – Done when

- [x] `GET /api/v1/pricing/ping` returns `{app: "pricing", status: "ok"}` for a logged-in user.
- [x] The same route returns 401 without a token.
- [x] A placeholder page is reachable from the main layout (replaced by the real screens in Phase 5).

## Phase 5 – Done when

- [x] Margin view: margin per product and category, with the store's tax mode (prices with or without tax); low and below-cost margins highlighted. Store-wide (see the open question in decisions.md about branch prices).
- [x] Cost change alerts: products whose cost went up, with the price that keeps the margin %; can be marked as done.
- [x] Price sensitivity with log-log regression (statsmodels OLS); category average when a product has too few price changes; value, R² and weeks saved per run.
- [x] Price suggestions with a plain-language reason and the expected effect on units and profit.
- [x] Owner rules: minimum margin, max change, max price per product, rounding; applied in a fixed order; Store Admin only can change them (tested).
- [x] Owner (or a user with "can approve") accepts or rejects each suggestion, or many at once (tested).
- [x] Accepted prices export to CSV and Excel and are marked as exported (tested).
- [x] No code path changes POS prices. There is no POS write anywhere in `pricing_app/`.
- [x] Every route checks the app and feature switch (403, tested); a tab is hidden after a 403.
- [x] Other stores' data is never returned (tested).
- [x] Runs: one at a time per store (409), last 3 kept, accepted and exported suggestions kept when old runs are deleted (tested); stale stores rerun every hour.
- [x] Tests check that suggestions never break a rule (500 random cases in tests; 10,323 suggestions under 72 rule sets in the evaluation).
- [x] Screens with loading, empty, not-enough-data and error states.
- [x] Evaluation script, results in `model_runs` and [results.md](results.md).

## Evaluation targets

| Metric | Target | Result (demo data, 26 weeks, 40 test cases, 2026-12-07) |
|--------|--------|---------------------------------------------------------|
| Rule breaks | 0 suggestions break an owner rule | **0** of 10,323 suggestions (72 rule sets × 257 products); 500 random cases in the tests: 0 |
| Error of predicted vs real change in weekly units (hold-out: latest price change, model fitted on the weeks before it) | Lower than the "no change" baseline | **5.09 pp** MAE (median 3.59) vs 15.30 pp for "no change" |
| Direction of the change (more or fewer units) | Right in most cases | **92%** (35 of 38) |
| R² of the log-log fit | Reported | Mean 0.371, median 0.343 (weekly data is noisy; the slope is still close, see next row) |
| Fitted vs true elasticity (demo generator) | Reported | Mean absolute error 0.259; elastic vs inelastic right for 95% |
| Automatic POS changes | 0 | 0 (no endpoint writes to a POS) |
| Cross-store leaks | 0 | 0 (tests with two stores) |

These numbers come from synthetic demo data whose demand follows the same curve the model assumes, so real stores will see larger errors. dunnhumby The Complete Journey has not been downloaded yet; run `python ml/eval/pricing_eval.py` after adding it (see `ml/README.md`). Details: [results.md](results.md).
