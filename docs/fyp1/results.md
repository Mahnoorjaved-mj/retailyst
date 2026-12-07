# Evaluation results

Purpose: the FYP-1 evaluation results of each app, with the target and whether it was met. The numbers are copied from each app's `docs/results.md` and `docs/criteria.md`; read those files for the full details.

## Read this first: limits

- **All numbers come from synthetic demo data** (`tools/make_demo_data.py`, seed 42). The demo data are generated with simple, known patterns (for Pricing, with the same demand curve the model assumes), so these results are **better than real store data will give** (`pricing_app/docs/results.md`, `pricing_app/docs/criteria.md`).
- **The public datasets were not downloaded**: Instacart and Online Retail II (Assortment), M5 (Stock) and dunnhumby The Complete Journey (Pricing). The scripts support them; the download steps are in `ml/README.md`.
- **The AI Assistant evaluation has not run**, because there are no API keys. No numbers are shown for it.
- Times were measured on the team laptop with other programs running, so they are only a rough guide (`stock_app/docs/results.md`).
- Every evaluation run is also saved in the `model_runs` table.

Full demo run on Neon: see PROGRESS.md

## Summary

| App          | Main target                                          | Result                      | Met?         | Source                            |
| ------------ | ---------------------------------------------------- | --------------------------- | ------------ | --------------------------------- |
| Assortment   | HitRate@5 better than the most-popular baseline      | 0.228 vs 0.170 (+34%)       | Yes          | `assortment_app/docs/criteria.md` |
| Stock        | LightGBM WAPE at least 10% lower than seasonal naive | 56.8% vs 70.2%: 19.1% lower | Yes          | `stock_app/docs/criteria.md`      |
| Pricing      | 0 suggestions break an owner rule                    | 0 of 10,323 suggestions     | Yes          | `pricing_app/docs/criteria.md`    |
| AI Assistant | At least 85% correct on the 25-question test set     | Not run yet: no API keys    | Not measured | `assistant_app/docs/results.md`   |

## Assortment

Source: `assortment_app/docs/results.md` (date 2026-12-06, saved in `model_runs`: yes). Script: `ml/eval/assortment_eval.py`.

### Setup

| Item                                                         | Value                                                    |
| ------------------------------------------------------------ | -------------------------------------------------------- |
| Dataset                                                      | Retailyst demo data (tools/make_demo_data.py, seed 42)   |
| Bills used                                                   | 49,019 (train 39,215, test 9,804)                        |
| Test cases (test bills with 2+ products, one product hidden) | 8,610                                                    |
| Mining                                                       | FP-Growth, min support 0.50%, item sets up to 3 products |
| Rules kept for recommending                                  | min confidence 5%, min lift 1.0                          |
| Rules found                                                  | 102                                                      |
| Random seed                                                  | 42                                                       |

### Results (top 5 recommendations)

| Method                  | HitRate@5 | Precision@5 | Recall@5 |
| ----------------------- | --------- | ----------- | -------- |
| FP-Growth rules         | 0.228     | 0.046       | 0.228    |
| FP-Growth + popular     | 0.263     | 0.053       | 0.263    |
| Most popular (baseline) | 0.170     | 0.034       | 0.170    |

- One product is hidden per test bill, so Recall@5 equals HitRate@5, and Precision@5 = HitRate@5 / 5.
- **FP-Growth rules** recommend only products that a rule links to the bill, so some bills get fewer than 5.
- **FP-Growth + popular** fills the empty places with the most popular products.

### Speed: FP-Growth vs Apriori (same training bills, same min support)

| Algorithm | Seconds | Item sets |
| --------- | ------- | --------- |
| FP-Growth | 1.38    | 171       |
| Apriori   | 5.91    | 171       |

### Targets

Source: `assortment_app/docs/criteria.md`.

| Metric                                 | Target                            | Result                | Met? |
| -------------------------------------- | --------------------------------- | --------------------- | ---- |
| HitRate@5, FP-Growth rules             | Better than most-popular baseline | 0.228 vs 0.170 (+34%) | Yes  |
| HitRate@5, FP-Growth + popular fill-in | Better than baseline              | 0.263                 | Yes  |
| FP-Growth time vs Apriori              | Faster                            | 1.38 s vs 5.91 s      | Yes  |

Not done: Instacart and Online Retail II numbers, "to be added when the datasets are downloaded" (`assortment_app/docs/criteria.md`).

## Stock

Source: `stock_app/docs/results.md` (date 2026-12-06, saved in `model_runs`). Script: `ml/eval/stock_eval.py`.

### Setup

- Retailyst demo data (tools/make_demo_data.py, seed 42).
- 900 product-branch series, 182 days (2026-06-08 to 2026-12-06).
- Hold-out: the last 56 days, forecast from 4 origins of 14 days each (rolling origin). Every model is trained again at each origin with only the days before it.
- Errors pooled over every product, branch, day and origin. MASE scale = mean absolute error of the one-week-back forecast on the training days.

### Results

| Model              | MAE   | RMSE  | WAPE  | MASE  | Time    |
| ------------------ | ----- | ----- | ----- | ----- | ------- |
| Seasonal naive     | 1.030 | 2.186 | 70.2% | 1.013 | 0.4 s   |
| ETS (Holt-Winters) | 0.827 | 1.589 | 56.4% | 0.813 | 142.4 s |
| LightGBM           | 0.833 | 1.579 | 56.8% | 0.819 | 80.2 s  |

- Lowest WAPE: ETS (Holt-Winters).
- LightGBM band (low to high) holds 87.2% of the real values (aim: about 80%).

### Targets

Source: `stock_app/docs/criteria.md`.

| Metric            | Target                                 | Result                                             | Met?                                                                                    |
| ----------------- | -------------------------------------- | -------------------------------------------------- | --------------------------------------------------------------------------------------- |
| WAPE (LightGBM)   | At least 10% lower than seasonal naive | 56.8% vs 70.2%: **19.1% lower**                    | Yes                                                                                     |
| WAPE (ETS)        | Reported                               | 56.4% (slightly better than LightGBM on this data) | Reported                                                                                |
| MASE              | Reported                               | naive 1.013, ETS 0.813, LightGBM 0.819             | Reported                                                                                |
| LightGBM band     | About 80% of real values inside        | 87.2%                                              | Not exactly: the band is slightly wide, which ADR 0016 calls "the safer side for stock" |
| Reorder formula   | Matches hand calculation               | 180 = 180                                          | Yes (unit test `test_reorder_worked_example`)                                           |
| Cross-store leaks | 0                                      | 0                                                  | Yes (`test_other_store_never_sees_these_results`)                                       |

### App run (not written by the script)

From `stock_app/docs/results.md`: the app's own run (`run_forecast`) on the same demo data, 7 Dec 2026, without the database: backtest on the last 4 weeks, WAPE naive 71.7%, ETS 55.7%, LightGBM 55.9%, **chosen per item 51.2%** (350 × naive, 298 × ETS, 252 × LightGBM), 135 s.

The "chosen" number is optimistic: each item's model is picked and scored on the same 4 weeks. The table above is the fair comparison (`stock_app/docs/criteria.md`).

Not done: the M5 dataset was not on the PC, so there are no M5 numbers (`stock_app/docs/criteria.md`).

## Pricing

Source: `pricing_app/docs/results.md` (date 2026-12-06, saved in `model_runs`: yes). Script: `ml/eval/pricing_eval.py`.

### Setup

| Item                                                    | Value                                                                                                       |
| ------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| Dataset                                                 | Retailyst demo data (tools/make_demo_data.py, seed 42)                                                      |
| Products with weekly sales                              | 300                                                                                                         |
| Weeks of data                                           | 26 (up to 2026-12-06)                                                                                       |
| Products with a usable latest price change (test cases) | 40                                                                                                          |
| Model                                                   | log(units) = a + b·log(price) (+ month dummies with 56+ weeks of history) (+ promo flag); OLS (statsmodels) |
| Own estimate needs                                      | 8+ weeks with sales and 4+ price levels before the change                                                   |
| Costs                                                   | cost prices from the data                                                                                   |

### Hold-out test: the latest price change of each product

The model is fitted only on the weeks before the change, then predicts the change in weekly units sold (up to 4 steady weeks before vs. after).

| Model                                  | Cases | R² (fit, mean) | R² (fit, median) | MAE (pp) | Median error (pp) | Direction right | No-change baseline MAE (pp) |
| -------------------------------------- | ----- | -------------- | ---------------- | -------- | ----------------- | --------------- | --------------------------- |
| App model, own estimates               | 37    | 0.371          | 0.343            | 4.55     | 3.40              | 91% (35)        | 14.48                       |
| App model, category average (fallback) | 3     | -              | -                | 11.71    | 14.75             | 100% (3)        | 25.49                       |
| App model, all cases                   | 40    | 0.371          | 0.343            | 5.09     | 3.59              | 92% (38)        | 15.30                       |
| Month dummies always on, all cases     | 40    | 0.542          | 0.566            | 7.96     | 7.43              | 87% (38)        | 15.30                       |

- pp = percentage points. Example: predicted -8% and real -11% is an error of 3 pp.
- Direction right: share of cases (with a real change of 1% or more; count in brackets) where the model said 'more' or 'fewer' units correctly.
- R² is from the fit on the training weeks (category averages have no R²).

### Demo data: fitted vs. true elasticity

| Model                   | Products | Fitted | Mean abs. error of b | Median abs. error of b | Elastic vs. inelastic right | Mean R² |
| ----------------------- | -------- | ------ | -------------------- | ---------------------- | --------------------------- | ------- |
| App model               | 40       | 40     | 0.259                | 0.185                  | 95%                         | 0.380   |
| Month dummies always on | 40       | 40     | 0.461                | 0.383                  | 92%                         | 0.524   |

### Rule check: no suggestion breaks an owner rule

| Products | Rule sets | Product × rule set checks | Suggestions made | Rule conflicts (no suggestion) | Violations |
| -------- | --------- | ------------------------- | ---------------- | ------------------------------ | ---------- |
| 257      | 72        | 18,504                    | 10,323           | 6,915                          | **0**      |

Rule sets: min margin 0/10/25%, max change 5/10/20%, rounding none / ends in 9 / nearest 5 / nearest 10, prices with 18% tax included and without tax; a random max price (85–115% of the current price) for about a third of the products.

### Targets

Source: `pricing_app/docs/criteria.md`.

| Metric                                            | Target                              | Result                                                                                      | Met?     |
| ------------------------------------------------- | ----------------------------------- | ------------------------------------------------------------------------------------------- | -------- |
| Rule breaks                                       | 0 suggestions break an owner rule   | **0** of 10,323 suggestions (72 rule sets × 257 products); 500 random cases in the tests: 0 | Yes      |
| Error of predicted vs real change in weekly units | Lower than the "no change" baseline | **5.09 pp** MAE (median 3.59) vs 15.30 pp for "no change"                                   | Yes      |
| Direction of the change (more or fewer units)     | Right in most cases                 | **92%** (35 of 38)                                                                          | Yes      |
| R² of the log-log fit                             | Reported                            | Mean 0.371, median 0.343                                                                    | Reported |
| Fitted vs true elasticity (demo generator)        | Reported                            | Mean absolute error 0.259; elastic vs inelastic right for 95%                               | Reported |
| Automatic POS changes                             | 0                                   | 0 (no endpoint writes to a POS)                                                             | Yes      |
| Cross-store leaks                                 | 0                                   | 0 (tests with two stores)                                                                   | Yes      |

Not done: dunnhumby The Complete Journey was not in `ml/data/dunnhumby/`, so it was not run (`pricing_app/docs/results.md`).

## AI Assistant

Source: `assistant_app/docs/results.md`, `assistant_app/docs/criteria.md`. Script: `ml/eval/assistant_eval.py`.

**Status: not run yet: no API keys.** No numbers are shown because the evaluation has not run. Nothing here is estimated.

What is ready:

- A test set of 25 questions for the demo store "Al-Noor Mart" (`assistant_app/eval/questions.json`: 23 data questions and 2 that must be declined).
- The correct answers come from our own code (`assistant_app/eval/make_answers.py`), never from a model.
- The grading code is unit tested (`tests/assistant_app/test_eval_grading.py`).

| Metric                             | Target                                                     | Result                                                                    |
| ---------------------------------- | ---------------------------------------------------------- | ------------------------------------------------------------------------- |
| Correct answers                    | At least **85%** on the 25-question test set, per provider | Not run                                                                   |
| Response time                      | Reported (average seconds per question, per provider)      | Not run                                                                   |
| Invented numbers                   | 0                                                          | Not run                                                                   |
| Cross-store and cross-branch leaks | 0                                                          | Covered by unit tests with a fake provider (see [testing.md](testing.md)) |

How to run it when a key is added (from `assistant_app/docs/results.md`):

```powershell
.venv\Scripts\python -m alembic upgrade head
.venv\Scripts\python tools\make_demo_data.py
.venv\Scripts\python tools\setup_demo.py
.venv\Scripts\python ml\eval\assistant_eval.py
```

## Core platform (demo data checks)

Source: `core/docs/criteria.md` and `PROGRESS.md` ("Demo data results (6 Dec 2026)", local PostgreSQL 16).

| Metric                                           | Target                                         | Result                                                              | Met? |
| ------------------------------------------------ | ---------------------------------------------- | ------------------------------------------------------------------- | ---- |
| Product name matching on demo data               | 10 of 10 planted variants found, 0 false pairs | 10 suggestions = the 10 planted variants; no false pairs            | Yes  |
| Bad rows caught on demo data                     | 12 of 12 (10 bad rows + 2 duplicate lines)     | 12 rejected rows: the 10 planted bad rows and the 2 duplicate lines | Yes  |
| Sales upload time (118,000 rows, local database) | Under 60 seconds                               | 117,927 rows in 40 s                                                | Yes  |

## Phase 3 demo run on Neon (7 Dec 2026)

Source: `PROGRESS.md`, `docs/reports/phase-3.md`.

| Step                                   | Result                                                                                                          |
| -------------------------------------- | --------------------------------------------------------------------------------------------------------------- |
| Demo data (6 months, seed 42)          | 167,174 sales rows → 167,162 loaded, 12 rejected; 49,265 bills; 300 products; 900 stock rows                    |
| First Assortment run                   | 49,019 bills, 112 products, **47 rules**, 2.0 s                                                                 |
| POS simulator (60 bills, 1 per second) | 60 accepted (202), 3 duplicates (200), 2 bad bills rejected with reasons; status "Connected", 63 requests today |
| Rerun after new sales                  | 49,077 bills (+58), 47 rules, 1.3 s; stale flag on before, off after                                            |

The evaluation (102 rules) and the app run (47 rules) use different settings: the evaluation mines the 39,215 training bills and keeps rules with min confidence 5% (`assortment_app/docs/results.md`); the app run mines all bills in its period with the "All" mode, which needs confidence 20% (ADR 0015).
