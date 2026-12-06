"""One global LightGBM model for all products and branches of a store.

- Point forecast: a model with the Tweedie objective (good for sales counts with many zeros).
- Low and high: two quantile models (alpha 0.1 and 0.9), so 80% of days should fall inside.
- Multi-step: recursive. Day 1 is forecast from real sales; its forecast then fills the lags
  and averages for day 2, and so on up to 30 days. One model serves every horizon (7, 14, 30).
- Light for a laptop: 31 leaves, 150 trees (100 for the band), 2 threads, and at most
  400,000 training rows (the most recent days are kept).
"""

import numpy as np
import pandas as pd

from stock_app.backend.features import CATEGORICAL, FeatureBuilder, codes, extend_price

MAX_TRAIN_ROWS = 400_000
FIRST_DAY = 7  # training starts when at least lag_7 exists

BASE_PARAMS = {
    "n_estimators": 150,
    "learning_rate": 0.07,
    "num_leaves": 31,
    "min_child_samples": 20,
    "subsample": 0.8,
    "subsample_freq": 1,
    "colsample_bytree": 0.9,
    "max_bin": 63,
    "force_col_wise": True,
    "n_jobs": 2,
    "random_state": 42,
    "verbose": -1,
}
POINT = {"objective": "tweedie", "tweedie_variance_power": 1.2}
QUANTILES = {"low": 0.1, "high": 0.9}
QUANTILE_TREES = 100  # the band needs less detail than the point forecast


def first_sale_index(qty: np.ndarray) -> np.ndarray:
    sold = qty > 0
    return np.where(sold.any(axis=1), sold.argmax(axis=1), qty.shape[1])


def training_rows(
    qty: np.ndarray, builder: FeatureBuilder, max_rows: int = MAX_TRAIN_ROWS
) -> tuple[np.ndarray, np.ndarray]:
    """(X, y) from every day of every series after its first sale (newest days first kept)."""
    n, total = qty.shape
    first = first_sale_index(qty)
    blocks_x, blocks_y, rows = [], [], 0
    for t in range(total - 1, FIRST_DAY - 1, -1):
        live = first <= t
        if not live.any():
            continue
        blocks_x.append(builder.column(qty, t)[live])
        blocks_y.append(qty[live, t])
        rows += int(live.sum())
        if rows >= max_rows:
            break
    if not blocks_x:
        return np.empty((0, 12)), np.empty(0)
    return np.vstack(blocks_x), np.concatenate(blocks_y)


class GlobalModel:
    """Train on a matrix of daily sales, then forecast every series `horizon` days ahead."""

    def __init__(self, n_estimators: int | None = None):
        self.params = dict(BASE_PARAMS)
        if n_estimators:
            self.params["n_estimators"] = n_estimators
        self.models: dict = {}

    def fit_forecast(
        self,
        qty: np.ndarray,
        price: np.ndarray,
        days: pd.DatetimeIndex,
        categories: list[str],
        branches: list[str],
        horizon: int,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray] | None:
        """Returns (value, low, high), each (n_series, horizon), or None if it cannot train."""
        import lightgbm as lgb

        n, total = qty.shape
        future_days = pd.date_range(days[0], periods=total + horizon, freq="D")
        builder = FeatureBuilder(
            extend_price(price, horizon), future_days, codes(categories), codes(branches)
        )
        x, y = training_rows(qty, builder)
        if len(y) < 200 or y.sum() <= 0:
            return None

        self.models = {"value": lgb.LGBMRegressor(**self.params, **POINT)}
        for name, alpha in QUANTILES.items():
            params = {
                **self.params,
                "n_estimators": min(self.params["n_estimators"], QUANTILE_TREES),
            }
            self.models[name] = lgb.LGBMRegressor(**params, objective="quantile", alpha=alpha)
        for model in self.models.values():
            model.fit(x, y, categorical_feature=CATEGORICAL)

        path = np.hstack([qty, np.zeros((n, horizon))])
        out = {name: np.zeros((n, horizon)) for name in self.models}
        for h in range(horizon):
            t = total + h
            features = builder.column(path, t)
            for name, model in self.models.items():
                out[name][:, h] = np.clip(model.predict(features), 0, None)
            path[:, t] = out["value"][:, h]
        low = np.minimum(out["low"], out["value"])
        high = np.maximum(out["high"], out["value"])
        return out["value"], low, high
