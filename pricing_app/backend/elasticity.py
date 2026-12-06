"""Price sensitivity (elasticity) with a log-log regression.

For each product, one point per week: total quantity and average shelf price. We fit
    log(qty) = a + b * log(price) + month dummies (+ promo flag)
with ordinary least squares (statsmodels). Month dummies are added only when the product's weeks
span at least MONTHS_MIN_WEEKS (56) weeks, so the same month is seen in two years. With less
history, a month dummy cannot be told apart from a price step that lasted about a month, and it
takes the price effect away (see pricing_app/docs/results.md). The promo flag is added when
some weeks are promo weeks (most units sold with a line discount) and some are not.

The slope b is the elasticity: if the price goes up 1%, sales change by about b%.
b < -1 = "elastic" (sales react strongly), -1 <= b < 0 = "inelastic" (sales hardly react).

A product needs at least MIN_WEEKS weeks with sales and MIN_PRICE_LEVELS different prices
(prices that differ by 1% or more). Otherwise it gets the category average: the median of the
own estimates of the products in the same category (source 'category').
"""

import math
import statistics
from dataclasses import dataclass

import numpy as np
import pandas as pd
import statsmodels.api as sm

from pricing_app.backend.sales import WeekPoint

MIN_WEEKS = 8
MIN_PRICE_LEVELS = 4
LOOKBACK_WEEKS = 104
MONTHS_MIN_WEEKS = 56
MIN_DEGREES_OF_FREEDOM = 4  # leftover points after all model terms, else drop the extras


@dataclass
class Fit:
    value: float
    r2: float | None
    points: int
    source: str  # own or category


def price_levels(points: list[WeekPoint]) -> int:
    """How many different prices: weekly prices in 1% steps around the median price."""
    if not points:
        return 0
    middle = statistics.median(p.price for p in points)
    if middle <= 0:
        return 0
    return len({round(math.log(p.price / middle) * 100) for p in points if p.price > 0})


def has_enough_data(points: list[WeekPoint]) -> bool:
    return len(points) >= MIN_WEEKS and price_levels(points) >= MIN_PRICE_LEVELS


def _design(points: list[WeekPoint], months: bool, promo: bool) -> pd.DataFrame:
    frame = pd.DataFrame({"log_price": [math.log(p.price) for p in points]})
    if promo:
        frame["promo"] = [1.0 if p.promo else 0.0 for p in points]
    if months:
        labels = pd.Series([p.week_start.month for p in points], dtype="category")
        dummies = pd.get_dummies(labels, prefix="m", drop_first=True, dtype=float)
        frame = pd.concat([frame, dummies], axis=1)
    return sm.add_constant(frame, has_constant="add")


def fit_elasticity(
    points: list[WeekPoint], months: str = "auto", use_promo: bool = True
) -> Fit | None:
    """Fit the log-log model for one product. None if there is not enough data.
    months: "auto" (the app: only with 56+ weeks of history), "always" or "never"."""
    points = [p for p in points if p.qty > 0 and p.price > 0]
    if not has_enough_data(points):
        return None
    promo_flags = {p.promo for p in points}
    promo = use_promo and len(promo_flags) == 2
    span = (points[-1].week_start - points[0].week_start).days // 7 + 1 if points else 0
    wanted = months == "always" or (months == "auto" and span >= MONTHS_MIN_WEEKS)
    with_months = wanted and len({p.week_start.month for p in points}) >= 2
    y = np.log([p.qty for p in points])
    for add_months, add_promo in ((with_months, promo), (False, promo), (False, False)):
        x = _design(points, add_months, add_promo)
        if len(points) - x.shape[1] >= MIN_DEGREES_OF_FREEDOM:
            break
    else:
        return None
    result = sm.OLS(y, x).fit()
    value = float(result.params["log_price"])
    r2 = float(result.rsquared)
    if not math.isfinite(value):
        return None
    return Fit(value=value, r2=r2 if math.isfinite(r2) else None, points=len(points), source="own")


def estimate_all(
    points_by_product: dict[str, list[WeekPoint]],
    categories: dict[str, str | None],
    months: str = "auto",
) -> dict[str, Fit]:
    """Own fit where possible, else the category average. Products in a category with no own
    estimate get nothing (no suggestion)."""
    fits: dict[str, Fit] = {}
    for pid, points in points_by_product.items():
        fit = fit_elasticity(points, months=months)
        if fit is not None:
            fits[pid] = fit
    by_category: dict[str | None, list[float]] = {}
    for pid, fit in fits.items():
        by_category.setdefault(categories.get(pid), []).append(fit.value)
    averages = {cat: statistics.median(values) for cat, values in by_category.items()}
    for pid, points in points_by_product.items():
        if pid in fits:
            continue
        category = categories.get(pid)
        if category in averages:
            fits[pid] = Fit(averages[category], None, len(points), "category")
    return fits
