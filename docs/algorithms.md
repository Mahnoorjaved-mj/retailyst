# Algorithms

Purpose: Short list of the methods each app uses, what they do, and when they are built.

## Summary

| Method | App | Phase | Library |
|--------|-----|-------|---------|
| FP-Growth | Assortment | 3 | mlxtend |
| Apriori (baseline) | Assortment | 3 | mlxtend |
| Seasonal naive (baseline) | Stock | 4 | pandas / statsforecast |
| ETS (baseline) | Stock | 4 | statsmodels |
| LightGBM | Stock | 4 | lightgbm |
| Log-log regression | Pricing | 5 | statsmodels / scikit-learn |
| Tool calling with LLMs | AI Assistant | 5 | Gemini API, Groq API |
| Fuzzy name matching | Core | 2 | RapidFuzz |
| HMAC webhook signatures | Core | 3 | Python `hmac` (standard library) |

Phase 3 confirmed: mlxtend 0.25 for FP-Growth and Apriori; Python `hmac` for webhook signatures. Phases 4 and 5 confirm theirs.

## Details

### FP-Growth and Apriori (Assortment)

- What: Finds sets of products that are often bought in the same bill.
- Used for: Bundles, "bought together" recommendations, shelf suggestions.
- Apriori is the simple baseline. FP-Growth is the main method because it is faster on large data.
- Measured by HitRate@5 against a most-popular-items baseline.
- Final thresholds (Phase 3):

| Mode | Min support | Min confidence | Min lift |
|------|-------------|----------------|----------|
| Strong | 2% | 50% | 1.5 |
| Medium | 1% | 30% | 1.2 |
| All | 0.5% | 20% | 1.0 |

- Item sets up to 3 products. Fewer than 500 bills in the period: "not enough data".
- Formulas: support = bills with A and B / all bills; confidence = support(A,B) / support(A); lift = confidence / support(B).
- Result on the 6-month demo data (49,019 bills): HitRate@5 0.228 (rules) vs 0.170 (most popular), +34%; FP-Growth 1.38 s vs Apriori 5.91 s. See `assortment_app/docs/results.md`.

### Seasonal naive (Stock)

- What: Forecast = sales on the same day last week (or last season).
- Used for: Baseline that every other forecast must beat.

### ETS (Stock)

- What: Exponential smoothing with error, trend and season parts.
- Used for: Second, stronger baseline.

### LightGBM (Stock)

- What: Gradient boosted trees trained on past sales, calendar and price features.
- Used for: Main demand forecast per product and branch.
- Target: WAPE at least 10% lower than seasonal naive.

### Log-log regression (Pricing)

- What: Regress log(quantity) on log(price). The slope is the price elasticity.
- Used for: Price sensitivity and price suggestions inside owner rules.
- Reported with R² on held-out data.

### Tool calling (AI Assistant)

- What: The LLM picks one of our fixed, read-only data tools. Our code runs the tool and returns the numbers.
- Used for: Plain-language answers, explanations and daily brief.
- Numbers always come from our code, never from the model.

### RapidFuzz name matching (Core)

- What: Fuzzy string matching between product names.
- Used for: Matching product names in uploaded files to existing products in the Data Hub.

### HMAC webhook signatures (Core)

- What: The POS signs each request with a shared secret. We check the signature.
- Used for: Making sure webhook sales really come from the store's POS. Bill IDs prevent duplicates.
