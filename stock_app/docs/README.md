# Stock

Purpose: Describe the Stock app ("Forecast and reorder"): how much each branch will sell, what to order now, and which stock is stuck.

## What it does

Stock forecasts the daily sales of every product in every branch for the next 30 days. From the forecast and the stock on hand it builds a reorder list, warns about products that will run out before a delivery can arrive, finds dead stock and ranks fast and slow items.

The app only suggests orders. It never places an order by itself.

## Who uses it

| Role | Uses it to |
|------|------------|
| Store admin | See stock risk across all branches, set delivery and safety days, start a forecast. |
| Staff (purchase or branch manager) | Get the reorder list and act on alerts (only their branches). Order settings are read-only. |

## Screens

| Tab | Shows | Feature switch |
|-----|-------|----------------|
| Overview | Items to reorder, running out soon, dead stock value, forecast accuracy, last run, data up to, **Run forecast now**, recent runs | (app) |
| Forecast | Search a product: last 8 weeks of sales and the forecast (7, 14 or 30 days) with a low-high band, the model used, accuracy, a "Low confidence" badge, model per branch | `stock.forecast` |
| Reorder list | Product, branch, stock, days of cover, reorder quantity and the reason in plain words; filters (category, search, show all); Excel and CSV export | `stock.reorder_list` |
| Alerts | Products whose days of cover are fewer than the delivery days | `stock.stockout_alerts` |
| Dead stock | Products with stock and no sales for 60 days: last sale, days without sales, money stuck | `stock.dead_stock` |
| Fast and slow | Units sold per day in the last 28 days; top 20% fast, bottom 30% slow | `stock.velocity` |
| Order settings | Delivery days and safety days for the whole store, a category or one product. Store Admin edits; others read | (app) |

A tab is hidden when its feature is switched off for the store (the API answers 403). Staff see only the branches they were given. The branch picker in the header (`?branch=`) filters every tab.

Empty and error states: "Upload sales and stock first" (no sales), "Not enough data" (fewer than 28 days of sales), "No forecast yet", "The forecast is running" (the page checks every 3 seconds), and a short error with "Try again".

## How it works

1. **Daily series** per product and branch from bill lines joined with bills, in the store's time zone. Refund lines have a negative quantity, so they subtract; a day below 0 counts as 0. Missing days are 0. Period: the last 365 days up to the last day with sales.
2. **Three models** (`backend/baselines.py`, `backend/lgbm.py`):
   - Seasonal naive: same weekday last week.
   - ETS (Holt-Winters, additive weekly season, statsmodels) for series with at least 4 weeks since the first sale; seasonal naive otherwise.
   - LightGBM: one global model for all products and branches. Features: sales 7, 14 and 28 days before; averages of the last 7 and 28 days; day of week, day of month, month; price (average unit price of the day, forward filled) and a promotion flag (price at least 8% below the 28-day median); category and branch. Recursive day-by-day forecast. Two quantile models (0.1 and 0.9) give the low-high band.
3. **Model choice** (`backend/select.py`): hide the last 4 weeks, forecast them with all three models, and keep per product and branch the model with the lowest WAPE (ties: the simpler model). Then forecast 30 days with that model on all data.
4. **Confidence**: less than 8 weeks since the first sale of the product in the branch = "low". A store with less than 8 weeks of data gets no backtest (all "low"); less than 4 weeks = not enough data.
5. **Stock on hand** (`backend/alerts.py`): the latest stock count (`stock_levels`, newest `as_of`) minus the net units sold after that day (sales on the count day are taken as already counted). Never below 0. Products without a stock count get no reorder line.
6. **Reorder** (`backend/reorder.py`): reorder quantity = forecast during delivery + safety stock − stock on hand, never below 0, rounded up. Safety stock = safety days × average daily forecast (average of the next 7 days, or of the delivery time if longer), or a fixed safety quantity. Example: 60 a day, delivery 3 days, safety 2 days (120), stock 120 → 180 + 120 − 120 = **180**, reason "2 days of stock left, delivery takes 3 days".
7. **Alerts**: running out soon = days of cover (stock ÷ average daily forecast) < delivery days. Dead stock = stock > 0 and no sale for 60 days (counted back from the last day with sales); money stuck = stock × cost price when the cost is known.
8. **Fast and slow**: units sold per day in the last 28 days, ranked; top 20% fast, bottom 30% slow.
9. **Runs**: **Run forecast now** or the nightly job (21:00 UTC, about 2 am in Pakistan) for stores whose data is stale (new sales). One run at a time per store (409 otherwise). Only the latest run's forecasts and reorder items are kept, plus the last 3 runs (ADR 0016).

### Order settings

| Level | Example | Wins over |
|-------|---------|-----------|
| Product | Milk 1L: delivery 1 day, safety 1 day | category and store |
| Category | Dairy: delivery 2 days | store |
| Store | whole store: delivery 3 days, safety 2 days | the defaults |

Defaults when nothing is saved: delivery 3 days, safety 2 days of sales. Changes are used from the next run.

## Data it needs

- Sales bills (Data Hub upload or POS webhook). At least 28 days; 8 weeks or more for a measured accuracy.
- Stock counts per product and branch (`stock.csv` upload). Without them the forecast works but the reorder list and alerts stay empty.
- Product categories (for LightGBM and the settings) and cost prices (for money stuck), optional.

## Code

| Part | File |
|------|------|
| Tables | `backend/models.py`, migration `core/migrations/versions/0008_stock.py` |
| Daily series | `backend/series.py` |
| Seasonal naive, ETS | `backend/baselines.py` |
| LightGBM features and model | `backend/features.py`, `backend/lgbm.py` |
| Backtest and model choice | `backend/select.py` |
| Reorder formula, settings, fast/slow | `backend/reorder.py` |
| Stock on hand, alert rules | `backend/alerts.py` |
| Runs, storage caps | `backend/service.py` |
| Nightly job | `backend/jobs.py` |
| Reading results | `backend/results.py` |
| Read-only tools for the AI Assistant | `backend/tools.py` |
| Demo step (`tools/setup_demo.py`) | `backend/demo.py` |
| API | `backend/router.py` → [api.md](api.md) |
| Screens | `frontend/` |
| Evaluation | `ml/eval/stock_eval.py` → [results.md](results.md) |

## Phase

Built in Phase 4 (planned 11–24 Jan 2027).

## Other docs

- [decisions.md](decisions.md) – choices made for this app
- [criteria.md](criteria.md) – when it is done and how it is measured
- [api.md](api.md) – endpoints
- [results.md](results.md) – evaluation numbers
- [integrations.md](integrations.md) – external services
- ADR [0016](../../docs/decisions/0016-stock-forecasting.md) – forecasting choices and storage
