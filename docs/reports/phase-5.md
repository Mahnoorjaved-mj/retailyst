# Phase 5 report – Pricing, AI Assistant and home page

Purpose: short report on what Phase 5 built, how to demo it, the numbers and the open questions.

Planned: 25 – 31 Jan 2027. Finished early: 7 Dec 2026.

## What was built

### Pricing

| Part              | What                                                                                                                                                                                                                            |
| ----------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Margins           | Margin per product from sales and cost history, low-margin list against the owner's minimum                                                                                                                                     |
| Cost alerts       | Cost increases with the price needed to keep the margin                                                                                                                                                                         |
| Price sensitivity | Log-log regression (OLS) of weekly units on price per product; month dummies only with 56+ weeks of history; category average when a product has too few price changes                                                          |
| Price suggestions | Candidate prices inside the owner's rules (maximum change, minimum margin, maximum price, rounding such as prices ending in 9; prices with or without tax); no suggestion when the rules conflict (counted as `rule_conflicts`) |
| Approval          | Accept / reject / export need the "can approve prices" permission; only a Store Admin changes rules. Retailyst never changes prices in the POS: approved prices are exported (CSV)                                              |
| Screens           | 6 tabs: Overview, Margins, Cost alerts, Price suggestions, Price vs sales, Price rules and tax                                                                                                                                  |
| Jobs and tools    | Hourly rerun for stale stores; read-only tools `margins`, `low_margin_products`, `price_suggestions`, `cost_increases`                                                                                                          |
| Evaluation        | `ml/eval/pricing_eval.py`, saved in `model_runs` and `pricing_app/docs/results.md` (ADR 0017)                                                                                                                                   |

### AI Assistant (web, basic)

| Part         | What                                                                                                                                                                                         |
| ------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Providers    | Gemini (main) and Groq (fallback) over plain REST with `httpx`; one retry on the other provider on 429, timeout or 5xx; a fake provider for tests                                            |
| Tool calling | 13 read-only tools from the platform and the three apps; the model only sees tools of apps and features that are on and that the user can open; at most 5 tool calls per question (ADR 0019) |
| Numbers      | Every number comes from our tools; product and branch names are matched with RapidFuzz                                                                                                       |
| Limits       | Monthly question limit per store (429 with a clear message); "not set up" when there is no key                                                                                               |
| Screen       | Chat page with suggested questions, safe markdown (text nodes only) and own history                                                                                                          |
| Evaluation   | 25-question set for Al-Noor Mart (`assistant_app/eval/`), grader for numbers (within 1%) and product names                                                                                   |

### Home page

Key numbers from our own queries (sales today, this week, last week, change, bills, average bill; refunds taken off) and today's top actions from Stock, Pricing and Assortment, each linking to its screen. Apps or features the user cannot open are left out. Staff see only their branches.

## How to demo it (Windows)

1. `python tools/setup_demo.py`, then start the backend and frontend.
2. **Pricing > Cost alerts**: products whose cost went up, with the price needed to keep the margin.
3. **Pricing > Price suggestions**: accept two, reject one, **Export** the accepted prices as CSV.
4. **AI Assistant**: needs `GEMINI_API_KEY` or `GROQ_API_KEY` in `.env` (INTEGRATIONS.md). Ask the prepared questions from `docs/fyp1/demo-script.md`.
5. **Home**: key numbers and today's actions; click one.

## Numbers (Neon, 7 Dec 2026)

| Measure                                                       | Result                                                                                                                                    |
| ------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------- |
| Pricing demo run                                              | 273 products, 201 suggestions, 9 s                                                                                                        |
| Rule check                                                    | 0 violations in 10,323 suggestions (257 products × 72 rule sets)                                                                          |
| Hold-out test (40 products, fit before the last price change) | Error of predicted vs real change in weekly units: 5.09 points (median 3.59); "no change" guess 15.30; direction right 92%                |
| Fitted vs true elasticity                                     | Mean absolute error 0.259; elastic vs inelastic right 95%                                                                                 |
| AI Assistant evaluation                                       | **Not run**: no Gemini or Groq key on this PC. The 25 questions, the grader and the expected answers are ready; the target is 85% correct |
| Tests                                                         | Pricing: 19 unit + 8 database tests, 7 Vitest. AI Assistant: 15 unit + 6 database tests, 5 Vitest. Home: 2 database tests                 |

## Open questions

- Pricing results are optimistic: the demo demand follows the same curve the model assumes. dunnhumby is not downloaded.
- One 18% GST rate for all products. Real stores may need rates per category.
- The two default model names (`gemini-2.5-flash`, `llama-3.3-70b-versatile`) must be checked on the providers' model pages before the demo.
- Free tiers may use what we send to improve their products: use only demo or public data (INTEGRATIONS.md).
