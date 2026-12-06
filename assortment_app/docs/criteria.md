# Assortment Criteria

Purpose: Define when the Assortment app is done and how we measure it.

## Phase 3 – Done when

- [x] Baskets per bill, refunds left out, period and branch filters.
- [x] FP-Growth finds item sets (up to 3 products); Apriori runs as a baseline in the evaluation.
- [x] Rules with support, confidence, lift and bills count; modes Strong / Medium / All and Expert.
- [x] "Not enough data" below 500 bills.
- [x] Recommendations, bundles, shelf suggestions, branch comparison and seasonal view.
- [x] Every route checks access and the feature switch; other stores' results are never returned (tested).
- [x] New sales mark results stale; the scheduler reruns only stale stores; one run at a time.
- [x] Storage caps (5,000 rules, 1,000 item sets, last 3 runs) (tested).
- [x] Screens for every feature, with loading, empty, "not enough data" and error states.
- [x] Export of rules to CSV and Excel.
- [x] Evaluation script with results saved in `model_runs` and `results.md`.

## Evaluation targets

| Metric | Target | Result (6-month demo data, 49,019 bills, 2026-12-07) |
|--------|--------|--------------------------------|
| HitRate@5, FP-Growth rules | Better than most-popular baseline | 0.228 vs 0.170 (+34%) |
| HitRate@5, FP-Growth + popular fill-in | Better than baseline | 0.263 |
| FP-Growth time vs Apriori | Faster | 1.38 s vs 5.91 s |

Details and how to rerun: [results.md](results.md). Instacart and Online Retail II numbers: to be added when the datasets are downloaded (see `ml/README.md`).
