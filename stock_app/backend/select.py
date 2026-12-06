"""Pick the best model per product and branch, then forecast 30 days ahead.

1. Backtest: hide the last 4 weeks, forecast them with seasonal naive, ETS and LightGBM,
   and compare with the real sales.
2. For each product and branch keep the model with the lowest WAPE on those 4 weeks
   (ties go to the simpler model: seasonal naive, then ETS, then LightGBM).
3. Forecast 30 days from the last day with sales with the chosen model (trained on all data).

Fewer than 8 weeks since a product's first sale in a branch: confidence "low".
Fewer than 8 weeks of store data: no backtest (seasonal naive or ETS, all "low").
Fewer than 4 weeks of store data: not enough data.
"""

import time
from dataclasses import dataclass, field

import numpy as np

from stock_app.backend.baselines import band, ets_forecast, naive_errors, seasonal_naive
from stock_app.backend.lgbm import GlobalModel
from stock_app.backend.series import SeriesSet, history_days

MODELS = ("naive", "ets", "lightgbm")
HOLDOUT_DAYS = 28
HORIZON_DAYS = 30
MIN_STORE_DAYS = 28
LOW_CONFIDENCE_DAYS = 56


class NotEnoughData(Exception):
    pass


@dataclass
class ForecastResult:
    value: np.ndarray  # (n_series, horizon)
    low: np.ndarray
    high: np.ndarray
    model: list[str]
    wape: list[float | None]
    confidence: list[str]
    metrics: dict = field(default_factory=dict)


def wape(actual: np.ndarray, predicted: np.ndarray) -> float | None:
    """Sum of absolute errors / sum of actual sales. None when nothing was sold."""
    total = float(np.sum(actual))
    return float(np.sum(np.abs(actual - predicted)) / total) if total > 0 else None


def forecast_models(
    series: SeriesSet,
    end: int,
    horizon: int,
    models: tuple[str, ...] = MODELS,
    ets_rows: np.ndarray | None = None,
) -> dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]]:
    """Forecast every series from day `end` (exclusive) with each model: (value, low, high).

    ets_rows limits ETS to some series (others get seasonal naive, which ETS falls back to).
    """
    qty = series.qty[:, :end]
    n = qty.shape[0]
    out: dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]] = {}
    naive = np.zeros((n, horizon))
    naive_low, naive_high = np.zeros((n, horizon)), np.zeros((n, horizon))
    for i in range(n):
        naive[i] = seasonal_naive(qty[i], horizon)
        naive_low[i], naive_high[i] = band(naive[i], naive_errors(qty[i]))
    if "naive" in models:
        out["naive"] = (naive, naive_low, naive_high)
    if "ets" in models:
        value, low, high = naive.copy(), naive_low.copy(), naive_high.copy()
        rows = range(n) if ets_rows is None else np.flatnonzero(ets_rows)
        for i in rows:
            value[i], errors = ets_forecast(qty[i], horizon)
            low[i], high[i] = band(value[i], errors)
        out["ets"] = (value, low, high)
    if "lightgbm" in models:
        branches = [b for b, _ in series.keys]
        result = GlobalModel().fit_forecast(
            qty, series.price[:, :end], series.days[:end], series.categories, branches, horizon
        )
        out["lightgbm"] = result if result is not None else (naive, naive_low, naive_high)
    return out


def _overall(actual: np.ndarray, predicted: np.ndarray) -> dict:
    total = float(actual.sum())
    errors = np.abs(actual - predicted)
    return {
        "wape": round(float(errors.sum()) / total, 4) if total > 0 else None,
        "mae": round(float(errors.mean()), 4),
    }


def run_forecast(series: SeriesSet, horizon: int = HORIZON_DAYS) -> ForecastResult:
    """Backtest, pick a model per series and forecast `horizon` days. Raises NotEnoughData."""
    started = time.perf_counter()
    n, total = series.qty.shape
    if n == 0 or total < MIN_STORE_DAYS:
        raise NotEnoughData(f"Need at least {MIN_STORE_DAYS} days of sales.")

    age = history_days(series)
    confidence = ["low" if a < LOW_CONFIDENCE_DAYS else "normal" for a in age]
    metrics: dict = {"series": n, "days": total, "holdout_days": HOLDOUT_DAYS}
    chosen = np.zeros(n, dtype=int)
    series_wape: list[float | None] = [None] * n
    errors_by_series: list[np.ndarray | None] = [None] * n

    if total >= 2 * HOLDOUT_DAYS:
        cut = total - HOLDOUT_DAYS
        ets_ok = (cut - (total - age)) >= 28  # 4 weeks of history before the hidden weeks
        test = forecast_models(series, cut, HOLDOUT_DAYS, MODELS, ets_rows=ets_ok)
        actual = series.qty[:, cut:]
        abs_err = np.stack([np.abs(actual - test[m][0]).sum(axis=1) for m in MODELS])
        chosen = np.argmin(abs_err, axis=0)  # first (simplest) model wins a tie
        for i in range(n):
            picked = test[MODELS[chosen[i]]][0][i]
            series_wape[i] = wape(actual[i], picked)
            errors_by_series[i] = actual[i] - picked
        best = np.stack([test[MODELS[chosen[i]]][0][i] for i in range(n)])
        metrics["backtest"] = {m: _overall(actual, test[m][0]) for m in MODELS}
        metrics["backtest"]["chosen"] = _overall(actual, best)
        known = [w for w in series_wape if w is not None]
        metrics["mean_series_wape"] = round(float(np.mean(known)), 4) if known else None
        metrics["wape"] = metrics["backtest"]["chosen"]["wape"]
    else:
        # Short history: no backtest. ETS where possible, else seasonal naive.
        chosen = np.where(age >= 28, 1, 0)
        confidence = ["low"] * n
        metrics["wape"] = None
        metrics["note"] = "Less than 8 weeks of data: no backtest."

    needed = tuple(m for j, m in enumerate(MODELS) if (chosen == j).any())
    final = forecast_models(series, total, horizon, needed, ets_rows=chosen == 1)
    value, low, high = (np.zeros((n, horizon)) for _ in range(3))
    for i in range(n):
        name = MODELS[chosen[i]]
        value[i], low[i], high[i] = (part[i] for part in final[name])
        if name != "lightgbm" and errors_by_series[i] is not None:
            low[i], high[i] = band(value[i], errors_by_series[i])

    names = [MODELS[c] for c in chosen]
    metrics["models_used"] = {m: names.count(m) for m in MODELS}
    metrics["low_confidence"] = confidence.count("low")
    metrics["seconds"] = round(time.perf_counter() - started, 2)
    return ForecastResult(value, low, high, names, series_wape, confidence, metrics)
