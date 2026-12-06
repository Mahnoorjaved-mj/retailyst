# 0016 – Stock forecasting: model choice, band, storage and nightly run

Date: 2026-12-07
Status: Accepted

## Context

The Stock app must forecast daily sales for every product in every branch (300 products × 3 branches = 900 series on the demo store) and turn them into a reorder list. It must run on a laptop with little memory, keep the Neon free plan small, and explain itself to shop owners. We need a baseline to prove that the main model helps (target: LightGBM WAPE at least 10% lower than seasonal naive).

## Decision

- **Three models** in our own Python code: seasonal naive (same weekday last week), ETS (statsmodels Holt-Winters, additive weekly season, no trend; only with 4+ weeks since the first sale) and **one global LightGBM model** for all products and branches (lags 7/14/28, 7 and 28-day averages, calendar, price and promotion flag, category and branch).
- **Model choice per product and branch**: hide the last 4 weeks, forecast them with all three models, keep the model with the lowest WAPE (ties go to the simpler model), then forecast with it on all data. The chosen model and its backtest WAPE are saved with every forecast row.
- **Recursive multi-step**: LightGBM forecasts day 1, puts that value into the lags and averages, then forecasts day 2, up to 30 days. One model serves the 7, 14 and 30-day views. Future price = last known price.
- **Band**: two LightGBM quantile models (alpha 0.1 and 0.9) give an 80% range. For seasonal naive and ETS: forecast ± 1.28 × spread of their backtest errors (or of their in-sample errors without a backtest). Never below 0.
- **Confidence**: less than 8 weeks since the first sale = "low". A store with less than 8 weeks of data gets no backtest (ETS or naive, all "low"); less than 4 weeks = `not_enough_data`.
- **Light training**: 150 trees (100 for the quantile models), 31 leaves, 63 bins, 2 threads, at most 400,000 training rows (newest days kept).
- **Storage caps** (Neon free plan): only the **latest finished run's** forecasts (30 days per product and branch) and reorder items are kept per store; older rows are deleted when a new run finishes. `forecast_runs` keeps the **last 3 finished runs** (with their metrics), and never deletes the run whose results are shown. Resolved alerts are deleted after 30 days. Demo store: 900 × 30 = 27,000 forecast rows.
- **Nightly job**: `stock_app/backend/jobs.py` registers `nightly_forecasts` at **21:00 UTC** (about 2 am in Pakistan) with the core scheduler (ADR 0014). It runs, one store after the other, every active store whose Stock results are stale and whose Stock app is on, and marks them fresh. Users can also click **Run forecast now**. One run at a time per store (409).

## Why

- No model wins everywhere. On the demo data (rolling origin, last 8 weeks) WAPE was naive 70.2%, ETS 56.4%, LightGBM 56.8%: both beat naive by far, and ETS and LightGBM are close. Picking per item uses the better one where it matters and keeps naive for very regular or very sparse items.
- One global LightGBM model learns from all items together, which helps items with short history, and trains in seconds instead of one model per item.
- Recursive forecasting needs one model instead of 30 (direct), so it is light enough for a laptop. Errors can build up over 30 days; the reorder list mostly uses the first 3–7 days, where this matters least.
- Quantile models give a band without assumptions about the error shape. Measured coverage on the demo data was 87.2% (aim about 80%), so the band is slightly wide, which is the safer side for stock.
- Keeping only the latest results is enough: users act on today's reorder list, and the run metrics keep the history of accuracy.

## Consequences

- A run on the demo store (900 series, 182 days) took 135 s for the forecasting part on the team laptop, mostly ETS fits and LightGBM training; it runs in the background. In that run the app picked naive for 350 items, ETS for 298 and LightGBM for 252.
- Old forecasts are not kept, so we cannot compare a past forecast with what really sold inside the app; the evaluation script (`ml/eval/stock_eval.py`) does that offline and saves to `model_runs`.
- ETS is skipped for series with less than 4 weeks since the first sale, and LightGBM falls back to seasonal naive when there are fewer than 200 training rows.
- If a store has many thousands of products, training rows are capped; we must watch run time and memory in the pilot.
