"""Evaluate Stock forecasts: seasonal naive vs ETS vs LightGBM (the app's own code).

Dataset (first one found):
  1. M5 Forecasting (Walmart)   ml/data/m5/sales_train_evaluation.csv (or _validation.csv),
                                calendar.csv, sell_prices.csv. Subset: one store and one
                                category (default CA_1 and HOBBIES), last 365 days.
  2. Retailyst demo data        ml/data/demo/sales.csv and products.csv
                                (python tools/make_demo_data.py)

Method (rolling origin):
  - Hold out the last 8 weeks (56 days). Forecast them from 4 origins, 14 days each:
    origin 1 forecasts days 1-14 of the hold-out using only data before day 1, origin 2
    forecasts days 15-28 using data before day 15, and so on.
  - Each model is trained again at each origin on all earlier days.
  - Errors are pooled over all products, branches, days and origins:
      MAE  = mean absolute error per product-branch-day
      RMSE = square root of the mean squared error
      WAPE = sum of absolute errors / sum of actual sales
      MASE = MAE / MAE of the one-week-back forecast on the training days (pooled)
  - Band coverage: share of actual values inside LightGBM's low-high band (aim: about 80%).

Run from the repo root:  python ml/eval/stock_eval.py
Options: --dataset demo|m5  --m5-store CA_1  --m5-category HOBBIES  --origins 4
         --step 14  --no-db (do not save to model_runs)
Results: printed, saved in model_runs (if DATABASE_URL works) and written to
stock_app/docs/results.md.
"""

import argparse
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from stock_app.backend.select import MODELS, forecast_models  # noqa: E402
from stock_app.backend.series import SeriesSet, build_series  # noqa: E402

DATA = ROOT / "ml" / "data"
RESULTS = ROOT / "stock_app" / "docs" / "results.md"
TARGET_DROP = 0.10  # LightGBM WAPE must be at least 10% lower than seasonal naive
LABELS = {"naive": "Seasonal naive", "ets": "ETS (Holt-Winters)", "lightgbm": "LightGBM"}


# ---------- Datasets ----------


def load_demo() -> tuple[str, SeriesSet]:
    folder = DATA / "demo"
    sales = pd.read_csv(folder / "sales.csv", dtype=str, encoding="utf-8-sig").fillna("")
    products = pd.read_csv(folder / "products.csv", dtype=str, encoding="utf-8-sig")
    sales["when"] = pd.to_datetime(sales["Date"], format="%d/%m/%Y %H:%M", errors="coerce")
    sales["qty"] = pd.to_numeric(sales["Qty"].str.replace(",", ""), errors="coerce")
    sales["price"] = pd.to_numeric(sales["Price"].str.replace(",", ""), errors="coerce")
    known = {"BR01", "BR02", "BR03"}
    # The same checks the Data Hub makes: bad dates, future dates, zero quantity, negative
    # price, unknown branch, missing bill number and negative quantity without the refund flag.
    last_day = sales.loc[sales["Bill No"].str.contains("BAD") == False, "when"].max()  # noqa: E712
    ok = (
        sales["when"].notna()
        & (sales["when"] <= last_day)
        & sales["qty"].notna()
        & (sales["qty"] != 0)
        & (sales["price"] >= 0)
        & sales["Branch"].isin(known)
        & (sales["Bill No"] != "")
        & ((sales["qty"] > 0) | (sales["Refund"] != ""))
    )
    sales = sales[ok].drop_duplicates(["Branch", "Bill No", "SKU", "Qty", "Price"])
    sold = sales["qty"].clip(lower=0)
    rows = pd.DataFrame(
        {
            "branch_id": sales["Branch"],
            "product_id": sales["SKU"],
            "day": sales["when"].dt.normalize(),
            "qty": sales["qty"],
            "sold_value": sold * sales["price"],
            "sold_qty": sold,
        }
    )
    categories = dict(zip(products["SKU"], products["Category"], strict=True))
    start, end = rows["day"].min().date(), rows["day"].max().date()
    series = build_series(rows, start, end, categories)
    return "Retailyst demo data (tools/make_demo_data.py, seed 42)", series


def load_m5(store: str, category: str, days: int = 365) -> tuple[str, SeriesSet]:
    folder = DATA / "m5"
    path = folder / "sales_train_evaluation.csv"
    if not path.exists():
        path = folder / "sales_train_validation.csv"
    wide = pd.read_csv(path)
    wide = wide[(wide["store_id"] == store) & (wide["cat_id"] == category)]
    day_cols = [c for c in wide.columns if c.startswith("d_")][-days:]
    calendar = pd.read_csv(folder / "calendar.csv", usecols=["d", "date", "wm_yr_wk"])
    calendar = calendar[calendar["d"].isin(day_cols)]
    prices = pd.read_csv(folder / "sell_prices.csv")
    prices = prices[prices["store_id"] == store]
    long = wide.melt(
        id_vars=["item_id", "dept_id"], value_vars=day_cols, var_name="d", value_name="qty"
    )
    long = long.merge(calendar, on="d").merge(prices, on=["item_id", "wm_yr_wk"], how="left")
    long = long[long["qty"] > 0]
    rows = pd.DataFrame(
        {
            "branch_id": store,
            "product_id": long["item_id"],
            "day": pd.to_datetime(long["date"]),
            "qty": long["qty"].astype(float),
            "sold_value": long["qty"] * long["sell_price"].fillna(0),
            "sold_qty": long["qty"].where(long["sell_price"].notna(), 0).astype(float),
        }
    )
    categories = dict(zip(wide["item_id"], wide["dept_id"], strict=True))
    start = pd.to_datetime(calendar["date"]).min().date()
    end = pd.to_datetime(calendar["date"]).max().date()
    series = build_series(rows, start, end, categories)
    return f"M5 Forecasting (Walmart), store {store}, category {category}, last {days} days", series


# ---------- Evaluation ----------


def evaluate(series: SeriesSet, origins: int, step: int) -> dict:
    total = series.qty.shape[1]
    holdout = origins * step
    if total - holdout < 56:
        sys.exit(f"Not enough days: {total} days, need {holdout + 56}.")
    errors = {m: [] for m in MODELS}
    actual_all, scale_parts, inside, seconds = [], [], [], dict.fromkeys(MODELS, 0.0)
    for k in range(origins):
        cut = total - holdout + k * step
        actual = series.qty[:, cut : cut + step]
        actual_all.append(actual)
        train = series.qty[:, :cut]
        scale_parts.append(np.abs(train[:, 7:] - train[:, :-7]).ravel())
        for model in MODELS:
            t0 = time.perf_counter()
            value, low, high = forecast_models(series, cut, step, (model,))[model]
            seconds[model] += time.perf_counter() - t0
            errors[model].append(actual - value)
            if model == "lightgbm":
                inside.append(((actual >= low) & (actual <= high)).ravel())
        print(f"  origin {k + 1}/{origins} done (day {cut + 1} of {total})")
    actual = np.hstack(actual_all)
    scale = float(np.concatenate(scale_parts).mean())
    table = {}
    for model in MODELS:
        e = np.hstack(errors[model])
        mae = float(np.abs(e).mean())
        table[model] = {
            "mae": round(mae, 4),
            "rmse": round(float(np.sqrt((e**2).mean())), 4),
            "wape": round(float(np.abs(e).sum() / actual.sum()), 4),
            "mase": round(mae / scale, 4) if scale > 0 else None,
            "seconds": round(seconds[model], 1),
        }
    table["lightgbm"]["band_coverage"] = round(float(np.concatenate(inside).mean()), 4)
    return table


# ---------- Output ----------


def save_to_db(dataset: str, params: dict, table: dict) -> str:
    try:
        from core.backend.database import SessionLocal
        from core.backend.models import ModelRun

        with SessionLocal() as db:
            for model, metrics in table.items():
                db.add(
                    ModelRun(
                        app="stock",
                        model=model,
                        dataset=dataset[:100],
                        params=params,
                        metrics=metrics,
                    )
                )
            db.commit()
        return "saved in model_runs"
    except Exception as exc:  # noqa: BLE001 - the evaluation still counts without a database
        return f"not saved in model_runs ({type(exc).__name__})"


def write_results(dataset: str, info: dict, table: dict, saved: str) -> None:
    naive, lgbm = table["naive"]["wape"], table["lightgbm"]["wape"]
    drop = (naive - lgbm) / naive if naive else 0.0
    met = drop >= TARGET_DROP
    best = min(table, key=lambda m: table[m]["wape"])
    rows = "\n".join(
        f"| {LABELS[m]} | {t['mae']:.3f} | {t['rmse']:.3f} | {t['wape']:.1%} | "
        f"{t['mase']:.3f} | {t['seconds']:.1f} s |"
        for m, t in table.items()
    )
    text = f"""# Stock Results

Purpose: Evaluation numbers for the Stock forecasts. Written by `ml/eval/stock_eval.py`.

Date: {info["date"]}

## Dataset

- {dataset}
- {info["series"]:,} product-branch series, {info["days"]} days ({info["start"]} to {info["end"]}).
- Days are summed per product and branch; refunds subtract; days without sales are 0.

## Settings

- Hold-out: the last {info["holdout"]} days, forecast from {info["origins"]} origins of
  {info["step"]} days each (rolling origin). Every model is trained again at each origin with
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
{rows}

- Lowest WAPE: {LABELS[best]}.
- LightGBM band (low to high) holds {table["lightgbm"]["band_coverage"]:.1%} of the real
  values (aim: about 80%).
- Target: LightGBM WAPE at least 10% lower than seasonal naive. Result: {drop:.1%} lower,
  so the target is **{"met" if met else "not met"}**.
- Database: {saved}.

## How to rerun

```powershell
.venv\\Scripts\\python ml\\eval\\stock_eval.py            # demo data, or M5 if it is in ml\\data\\m5
.venv\\Scripts\\python ml\\eval\\stock_eval.py --no-db    # do not save to model_runs
```

M5 download steps are in `ml/README.md`.
"""
    RESULTS.write_text(text, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--dataset", choices=["auto", "demo", "m5"], default="auto")
    parser.add_argument("--m5-store", default="CA_1")
    parser.add_argument("--m5-category", default="HOBBIES")
    parser.add_argument("--origins", type=int, default=4)
    parser.add_argument("--step", type=int, default=14)
    parser.add_argument("--no-db", action="store_true")
    args = parser.parse_args()

    m5_ready = (DATA / "m5" / "calendar.csv").exists()
    use_m5 = args.dataset == "m5" or (args.dataset == "auto" and m5_ready)
    if use_m5:
        dataset, series = load_m5(args.m5_store, args.m5_category)
    elif (DATA / "demo" / "sales.csv").exists():
        dataset, series = load_demo()
    else:
        sys.exit("No dataset found. Run: python tools/make_demo_data.py (see ml/README.md).")

    print(f"Dataset: {dataset}")
    print(f"Series: {len(series):,}, days: {series.qty.shape[1]}")
    table = evaluate(series, args.origins, args.step)
    info = {
        "date": datetime.now(UTC).date().isoformat(),
        "series": len(series),
        "days": series.qty.shape[1],
        "start": series.days[0].date().isoformat(),
        "end": series.end.isoformat(),
        "holdout": args.origins * args.step,
        "origins": args.origins,
        "step": args.step,
    }
    for model, metrics in table.items():
        print(f"{LABELS[model]:20} {metrics}")
    params = {k: info[k] for k in ("holdout", "origins", "step", "series", "days")}
    saved = (
        "not saved in model_runs (--no-db)" if args.no_db else save_to_db(dataset, params, table)
    )
    print(saved)
    write_results(dataset, info, table, saved)
    print(f"Written: {RESULTS.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
