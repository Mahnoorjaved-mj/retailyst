"""Features for the LightGBM model, built for one day at a time for every series at once.

For day t of series i (values only from days before t, so the same code works for training
and for the recursive forecast, where past days may be forecasts):
  lag_7, lag_14, lag_28   sales 7, 14 and 28 days before (missing = NaN)
  mean_7, mean_28         average sales of the 7 and 28 days before t
  dow, dom, month         day of week (0 = Monday), day of month, month
  price                   average unit price that day (forward filled; future = last price)
  promo                   1 when the price is at least 8% below the median price of the 28
                          days before (a likely promotion)
  category, branch        codes, used as categorical features
"""

import numpy as np
import pandas as pd

FEATURES = [
    "lag_7",
    "lag_14",
    "lag_28",
    "mean_7",
    "mean_28",
    "dow",
    "dom",
    "month",
    "price",
    "promo",
    "category",
    "branch",
]
CATEGORICAL = [FEATURES.index("category"), FEATURES.index("branch")]
LAGS = (7, 14, 28)
MEANS = (7, 28)
PROMO_DROP = 0.08


def extend_price(price: np.ndarray, horizon: int) -> np.ndarray:
    """Add `horizon` future days that keep the last known price."""
    if horizon <= 0:
        return price
    last = price[:, -1:] if price.shape[1] else np.full((price.shape[0], 1), np.nan)
    return np.hstack([price, np.repeat(last, horizon, axis=1)])


def promo_flags(price: np.ndarray) -> np.ndarray:
    """1.0 where the price is at least 8% below the median of the previous 28 days."""
    if price.size == 0:
        return np.zeros_like(price)
    median = pd.DataFrame(price.T).rolling(28, min_periods=1).median().shift(1).to_numpy().T
    with np.errstate(invalid="ignore"):
        flags = price <= (1 - PROMO_DROP) * median
    return flags.astype(float)


def codes(values: list[str]) -> np.ndarray:
    """Stable integer codes (sorted names), so the same name gets the same code in one run."""
    names = sorted(set(values))
    lookup = {name: i for i, name in enumerate(names)}
    return np.array([lookup[v] for v in values], dtype=float)


class FeatureBuilder:
    """Holds the inputs that do not change during a forecast: prices, dates and codes."""

    def __init__(
        self,
        price: np.ndarray,
        days: pd.DatetimeIndex,
        category_codes: np.ndarray,
        branch_codes: np.ndarray,
    ):
        self.price = price
        self.promo = promo_flags(price)
        self.days = days
        self.category = category_codes
        self.branch = branch_codes

    def column(self, qty: np.ndarray, t: int) -> np.ndarray:
        """Features of day t for every series: shape (n_series, len(FEATURES)).

        `qty` holds the sales (and forecasts) of days 0 .. t-1; later columns are ignored.
        """
        n = qty.shape[0]
        out = np.empty((n, len(FEATURES)))
        for j, lag in enumerate(LAGS):
            out[:, j] = qty[:, t - lag] if t - lag >= 0 else np.nan
        for j, size in enumerate(MEANS, start=len(LAGS)):
            start = max(0, t - size)
            out[:, j] = qty[:, start:t].mean(axis=1) if t > start else np.nan
        day = self.days[t]
        out[:, 5] = day.day_of_week
        out[:, 6] = day.day
        out[:, 7] = day.month
        out[:, 8] = self.price[:, t]
        out[:, 9] = self.promo[:, t]
        out[:, 10] = self.category
        out[:, 11] = self.branch
        return out
