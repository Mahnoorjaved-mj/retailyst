# Phase 4 report – Stock app

Purpose: short report on what Phase 4 built, how to demo it, the numbers and the open questions.

Planned: 11 – 24 Jan 2027. Finished early: 7 Dec 2026.

## What was built

| Part               | What                                                                                                                                                                                   |
| ------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Series             | Daily units per product and branch from bills (refunds subtract), filled with zeros, up to the last day with sales                                                                     |
| Models             | Seasonal naive (baseline), ETS (Holt-Winters, weekly season) and one global LightGBM model per store (Tweedie objective, low and high quantile models for the band)                    |
| Model choice       | Backtest on the last 4 weeks; the model with the lowest error is chosen per product and branch (ties go to the simpler model). Short history: no backtest, confidence "low" (ADR 0016) |
| Reorder list       | Reorder quantity = forecast during delivery + safety stock − stock on hand, never below 0, rounded up to the pack size; a reason in plain words for every row                          |
| Order settings     | Delivery days, safety days and pack size for the store, a category or one product (the most specific wins)                                                                             |
| Alerts             | Stock-out soon (days of cover below delivery days) and dead stock (stock but no sales for 30 days, with money stuck); open alerts are updated, old ones resolved                       |
| Fast and slow      | Velocity groups per branch                                                                                                                                                             |
| Screens            | 7 tabs: Overview, Forecast (chart with low–high band), Reorder list, Alerts, Dead stock, Fast and slow, Order settings; CSV and Excel export                                           |
| Jobs               | Nightly rerun for stale stores, "Run forecast now", one run at a time (409)                                                                                                            |
| Storage            | Only the latest run's forecast and reorder rows, last 3 runs (same rule as ADR 0015)                                                                                                   |
| AI Assistant tools | `product_forecast`, `reorder_list`, `stock_out_soon`, `dead_stock` (read-only)                                                                                                         |
| Evaluation         | `ml/eval/stock_eval.py`, saved in `model_runs` and `stock_app/docs/results.md`                                                                                                         |

## How to demo it (Windows)

```powershell
python tools/setup_demo.py                   # Al-Noor Mart + uploads + all app runs
uvicorn core.backend.main:app                # terminal 1
npm run dev                                  # terminal 2
```

1. Log in as the Store Admin printed by `setup_demo.py`. Open **Stock**: the overview shows items to reorder, items running out and dead stock.
2. **Reorder list**: every row has a reason, for example "2 days of stock left, delivery takes 3 days". Export to Excel.
3. **Forecast**: pick a fast item and a branch; the chart shows 30 days with the low–high band.
4. **Order settings**: set 5 delivery days for one category, click **Run forecast now** (about 2–3 minutes on Neon) and see the reorder quantities change.
5. Log in as the Gulshan branch manager: only Gulshan rows.

## Numbers (Neon and this PC, 7 Dec 2026)

| Measure                                                                    | Result                                                                                                                                                                                                 |
| -------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Demo run (`setup_demo.py`)                                                 | 900 product-branch series, 182 days; WAPE 51.3% (backtest, best model per item); 21 items to reorder, 20 running out soon, 54 dead stock                                                               |
| Run time                                                                   | 135 s on Neon right after the demo upload (forecasting itself 23 s; reading the series and saving 27,900 rows take the rest). Right after the 167,162-row upload PostgreSQL had no fresh table statistics yet, so the first Stock query (reading the series) used a bad plan and the run took 47 minutes. Fixed: the Data Hub now runs `ANALYZE` after uploads of 10,000+ rows |
| Evaluation (demo data, last 8 weeks held out, 4 starting points × 14 days) | WAPE: seasonal naive 70.2%, ETS 56.4%, LightGBM 56.8%                                                                                                                                                  |
| Target "LightGBM WAPE at least 10% lower than seasonal naive"              | Met: 19.1% lower                                                                                                                                                                                       |
| LightGBM low–high band                                                     | Holds 87.2% of real values (aim about 80%: a little wide, which is the safer side for stock)                                                                                                           |
| Tests                                                                      | 18 unit tests (worked example 60 a day, 3 days, safety 120, stock 120 → 180) and 8 database tests on Neon; 5 Vitest tests                                                                              |

## Open questions

- ETS is slightly better than LightGBM on the demo data. The demo data is synthetic, so this needs checking on M5 (the loader is written but M5 is not downloaded).
- WAPE is shown pooled over all items: the average of each item's WAPE is 121.6% because of slow sellers.
- Dead stock counts days from the last day with sales in the data, not from today, so old demo data does not mark everything dead.
- The forecast band for "All branches" is the sum of branch bands, so it is approximate.
- Reading the series and saving 27,900 rows take about 110 of the 135 s on Neon from Pakistan (open question 12: a closer region would help).
