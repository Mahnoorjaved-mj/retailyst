# Algorithms

Purpose: Short list of the methods each app uses, what they do, and when they are built.

## Summary

| Method | App | Phase | Library |
|--------|-----|-------|---------|
| FP-Growth | Assortment | 3 | mlxtend |
| Apriori (baseline) | Assortment | 3 | mlxtend |
| Seasonal naive (baseline) | Stock | 4 | numpy (own code) |
| ETS (Holt-Winters) | Stock | 4 | statsmodels |
| LightGBM | Stock | 4 | lightgbm |
| Log-log regression | Pricing | 5 | statsmodels |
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

- What: Forecast = sales on the same weekday last week (the last week repeats).
- Used for: Baseline that every other forecast must beat; also the fallback for very short series.
- Code: `stock_app/backend/baselines.py`.

### ETS (Stock)

- What: Holt-Winters exponential smoothing (statsmodels) with an additive weekly season and no trend.
- Used for: Second, stronger baseline; one of the three models the app picks from.
- Only for series with at least 4 weeks since the first sale; seasonal naive otherwise.

### LightGBM (Stock)

- What: One global gradient boosted tree model (lightgbm) for all products and branches of a store.
- Features: sales 7, 14 and 28 days before; average of the last 7 and 28 days; day of week, day of month, month; average unit price of the day (forward filled) and a promotion flag (price at least 8% below the 28-day median); category and branch as categorical features.
- Tweedie objective; 150 trees, 31 leaves, 2 threads, at most 400,000 training rows. Two quantile models (0.1 and 0.9) give the low-high band.
- Multi-step: recursive, day by day up to 30 days (each forecast feeds the next day's lags).
- Model choice: per product and branch, the model (naive, ETS, LightGBM) with the lowest WAPE on the last 4 weeks. Less than 8 weeks of history = "low confidence" (ADR 0016).
- Reorder: quantity = forecast during delivery + safety stock − stock on hand, never below 0, rounded up; safety stock = safety days × average daily forecast. Stock-out alert when days of cover < delivery days; dead stock = stock and no sale for 60 days.
- Result on demo data (rolling origin, last 8 weeks): WAPE naive 70.2%, ETS 56.4%, LightGBM 56.8%; LightGBM is 19.1% lower than naive, so the target (10%) is met. See `stock_app/docs/results.md`.

### Log-log regression (Pricing)

- What: One point per product and week (units sold, average shelf price). OLS (statsmodels 0.15) of log(units) on log(price), plus a promo flag when some weeks were mostly sold with a discount, plus month dummies only with 56+ weeks of history. The slope b is the price elasticity: 1% higher price, about b% change in units.
- Needs 8+ weeks and 4+ different prices; otherwise the product gets the median elasticity of its category ("category average").
- Suggested price: elastic (b < −1) the profit-best price cost × b ÷ (1 + b) on net prices; inelastic (−1 ≤ b < 0) +3%; b ≥ 0 none. Then the owner's rules in a fixed order: max change, minimum margin, max price, rounding. No suggestion when the rules cannot all be met (ADR 0017).
- Tax: net price = price ÷ 1.18 when prices include tax (one 18% GST rate).
- Expected effect: new units = units × (new price ÷ old price)^b.
- Code: `pricing_app/backend/elasticity.py`, `suggest.py`, `rules.py`.
- Evaluation (`ml/eval/pricing_eval.py`, demo data, 2026-12-07): hold-out of each product's latest price change, error of predicted vs real change in weekly units 5.09 percentage points (no-change baseline 15.30), direction right 92%, mean R² 0.371; 0 rule breaks in 10,323 suggestions. See `pricing_app/docs/results.md`.

### Tool calling (AI Assistant)

- What: The LLM picks one of our fixed, read-only data tools. Our code runs the tool and returns the numbers.
- Used for: Plain-language answers (Phase 5). Explanations and the daily brief are FYP-2.
- Numbers always come from our code, never from the model.
- Phase 5 confirmed: Gemini REST `generateContent` with function declarations (main) and Groq's OpenAI-compatible chat completions with tools (fallback), called with `httpx`; no SDKs. Default models `gemini-2.5-flash` and `llama-3.3-70b-versatile` (check them on the providers' model pages).
- Loop: question → model (only the tools of apps and features that are on and that the user can open) → tool calls → our code runs them (branch access checked inside every tool) → small JSON results (rounded, at most 15 rows, no IDs) → answer. At most 5 tool calls per question; then the model must answer with what it has.
- Product names are matched to the store's products with RapidFuzz (WRatio, 90+ and clearly ahead of the next match; otherwise the model is told to ask which one). Branches by code or name.
- Fallback: on 429, timeout or 5xx the same call is tried once on the other provider.
- Measured on a 25-question test set for "Al-Noor Mart" (numbers within 1% and product names), target 85% correct. See `ml/eval/assistant_eval.py` and `assistant_app/docs/results.md`.

### RapidFuzz name matching (Core)

- What: Fuzzy string matching between product names.
- Used for: Matching product names in uploaded files to existing products in the Data Hub.

### HMAC webhook signatures (Core)

- What: The POS signs each request with a shared secret. We check the signature.
- Used for: Making sure webhook sales really come from the store's POS. Bill IDs prevent duplicates.
