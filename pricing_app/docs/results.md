# Pricing – evaluation results

Purpose: how well the log-log price sensitivity predicts real sales changes, and proof that no suggestion breaks an owner rule.

Date: 2026-12-06. Saved in `model_runs`: yes.

## Setup

| Item | Value |
|------|-------|
| Dataset | Retailyst demo data (tools/make_demo_data.py, seed 42) |
| Products with weekly sales | 300 |
| Weeks of data | 26 (up to 2026-12-06) |
| Products with a usable latest price change (test cases) | 40 |
| Model | log(units) = a + b·log(price) (+ month dummies with 56+ weeks of history) (+ promo flag); OLS (statsmodels) |
| Own estimate needs | 8+ weeks with sales and 4+ price levels before the change |
| Costs | cost prices from the data |

## Hold-out test: the latest price change of each product

The model is fitted only on the weeks before the change, then predicts the change in weekly units sold (up to 4 steady weeks before vs. after).

| Model | Cases | R² (fit, mean) | R² (fit, median) | MAE (pp) | Median error (pp) | Direction right | No-change baseline MAE (pp) |
|-------|-------|----------------|------------------|----------|-------------------|-----------------|-----------------------------|
| App model, own estimates | 37 | 0.371 | 0.343 | 4.55 | 3.40 | 91% (35) | 14.48 |
| App model, category average (fallback) | 3 | - | - | 11.71 | 14.75 | 100% (3) | 25.49 |
| App model, all cases | 40 | 0.371 | 0.343 | 5.09 | 3.59 | 92% (38) | 15.30 |
| Month dummies always on, all cases | 40 | 0.542 | 0.566 | 7.96 | 7.43 | 87% (38) | 15.30 |

- pp = percentage points. Example: predicted -8% and real -11% is an error of 3 pp.
- Direction right: share of cases (with a real change of 1% or more; count in brackets) where the model said 'more' or 'fewer' units correctly.
- R² is from the fit on the training weeks (category averages have no R²).

## Demo data: fitted vs. true elasticity

The demo generator sets a true elasticity for the products with planned price changes (summary.json). Fitted on all weeks:

| Model | Products | Fitted | Mean abs. error of b | Median abs. error of b | Elastic vs. inelastic right | Mean R² |
|-------|----------|--------|----------------------|------------------------|-----------------------------|---------|
| App model | 40 | 40 | 0.259 | 0.185 | 95% | 0.380 |
| Month dummies always on | 40 | 40 | 0.461 | 0.383 | 92% | 0.524 |

## Rule check: no suggestion breaks an owner rule

| Products | Rule sets | Product × rule set checks | Suggestions made | Rule conflicts (no suggestion) | Violations |
|----------|-----------|---------------------------|------------------|--------------------------------|------------|
| 257 | 72 | 18,504 | 10,323 | 6,915 | **0** |

Rule sets: min margin 0/10/25%, max change 5/10/20%, rounding none / ends in 9 / nearest 5 / nearest 10, prices with 18% tax included and without tax; a random max price (85–115% of the current price) for about a third of the products.

## Notes

- The demo data are generated with the same kind of demand curve the model assumes (units follow price ^ b), so these numbers are better than real store data will give. dunnhumby The Complete Journey was not in ml/data/dunnhumby/, so it was not run; see ml/README.md.

## Rerun

```powershell
python tools/make_demo_data.py          # only if you use the demo data
python ml/eval/pricing_eval.py
```

To use dunnhumby The Complete Journey instead, see `ml/README.md`.
