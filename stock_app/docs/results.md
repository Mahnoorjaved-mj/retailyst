# Stock Results

Purpose: Evaluation numbers for the Stock forecasts. Written by `ml/eval/stock_eval.py`.

Date: 2026-12-06

## Dataset

- Retailyst demo data (tools/make_demo_data.py, seed 42)
- 900 product-branch series, 182 days (2026-06-08 to 2026-12-06).
- Days are summed per product and branch; refunds subtract; days without sales are 0.

## Settings

- Hold-out: the last 56 days, forecast from 4 origins of
  14 days each (rolling origin). Every model is trained again at each origin with
  only the days before it.
- Seasonal naive: same weekday last week.
- ETS: Holt-Winters, additive weekly season, no trend (statsmodels); seasonal naive for
  series with less than 4 weeks since the first sale.
- LightGBM: one global model; lags 7, 14, 28; averages of the last 7 and 28 days; day of
  week, day of month, month; price and promotion flag; category and branch. Tweedie
  objective, 150 trees (100 for the band models), 31 leaves, 2 threads. Recursive
  day-by-day forecast. Quantile models (0.1 and 0.9) give the band.
- Errors pooled over every product, branch, day and origin. MASE scale = mean absolute error
  of the one-week-back forecast on the training days.
- Times are for all origins together on the team laptop (4 cores, 8 GB, other programs
  running), so they are only a rough guide.

## Results

| Model | MAE | RMSE | WAPE | MASE | Time |
|-------|-----|------|------|------|------|
| Seasonal naive | 1.030 | 2.186 | 70.2% | 1.013 | 0.4 s |
| ETS (Holt-Winters) | 0.827 | 1.589 | 56.4% | 0.813 | 142.4 s |
| LightGBM | 0.833 | 1.579 | 56.8% | 0.819 | 80.2 s |

- Lowest WAPE: ETS (Holt-Winters).
- LightGBM band (low to high) holds 87.2% of the real
  values (aim: about 80%).
- Target: LightGBM WAPE at least 10% lower than seasonal naive. Result: 19.1% lower,
  so the target is **met**.
- Database: saved in model_runs.

## App run (not written by the script)

The app's own run (`stock_app/backend/select.py: run_forecast`) on the same demo data, 7 Dec 2026, without the database: backtest on the last 4 weeks, WAPE naive 71.7%, ETS 55.7%, LightGBM 55.9%, **chosen per item 51.2%** (350 × naive, 298 × ETS, 252 × LightGBM), 135 s. The chosen number is optimistic: each item's model is picked and scored on the same 4 weeks.

## How to rerun

```powershell
.venv\Scripts\python ml\eval\stock_eval.py            # demo data, or M5 if it is in ml\data\m5
.venv\Scripts\python ml\eval\stock_eval.py --no-db    # do not save to model_runs
```

M5 download steps are in `ml/README.md`.
