"""Order settings, the reorder formula and fast/slow items. Pure functions (no database).

Reorder quantity = forecast during delivery time + safety stock - stock on hand,
never below 0 and rounded up to whole units.
  - forecast during delivery time = forecast of the next `delivery_days` days
  - safety stock = safety_qty if set, else safety_days x average daily forecast
  - average daily forecast = average of the next 7 days (or of the delivery time if longer)
Days of cover = stock on hand / average daily forecast.

Example: 60 a day, delivery 3 days, safety 2 days (120), stock 120 -> 180 + 120 - 120 = 180.
"""

import math
from dataclasses import dataclass

DEFAULT_DELIVERY_DAYS = 3
DEFAULT_SAFETY_DAYS = 2.0
COVER_WINDOW = 7
FAST_SHARE = 0.2
SLOW_SHARE = 0.3


@dataclass(frozen=True)
class Setting:
    delivery_days: int = DEFAULT_DELIVERY_DAYS
    safety_days: float | None = DEFAULT_SAFETY_DAYS
    safety_qty: float | None = None


@dataclass(frozen=True)
class SettingRow:
    level: str  # store, category or product
    delivery_days: int
    safety_days: float | None = None
    safety_qty: float | None = None
    category: str | None = None
    product_id: str | None = None


class SettingsResolver:
    """The most specific row wins: product, then category, then store, then the defaults."""

    def __init__(self, rows: list[SettingRow]):
        self.store = next((r for r in rows if r.level == "store"), None)
        self.by_category = {r.category: r for r in rows if r.level == "category" and r.category}
        self.by_product = {
            str(r.product_id): r for r in rows if r.level == "product" and r.product_id
        }

    def get(self, product_id: str, category: str | None) -> Setting:
        row = (
            self.by_product.get(str(product_id))
            or (self.by_category.get(category) if category else None)
            or self.store
        )
        if row is None:
            return Setting()
        safety_days = row.safety_days
        if safety_days is None and row.safety_qty is None:
            safety_days = DEFAULT_SAFETY_DAYS
        return Setting(row.delivery_days, safety_days, row.safety_qty)


@dataclass(frozen=True)
class Reorder:
    stock_on_hand: float
    daily_forecast: float
    delivery_days: int
    forecast_during_delivery: float
    safety_stock: float
    reorder_qty: int
    days_of_cover: float | None
    reason: str


def _days(value: float) -> str:
    whole = math.floor(value)
    return "1 day" if whole == 1 else f"{whole} days"


def reason_text(
    stock: float, cover: float | None, delivery_days: int, qty: int, safety_stock: float
) -> str:
    delivery = f"delivery takes {_days(delivery_days)}"
    if cover is None:
        return "No sales expected soon"
    if stock <= 0:
        return f"Out of stock, {delivery}"
    if qty <= 0:
        return f"Enough stock for {_days(cover)}"
    if cover < delivery_days:
        return f"{_days(cover)} of stock left, {delivery}"
    return f"{_days(cover)} of stock left, {delivery} and safety stock is {safety_stock:g} units"


def compute_reorder(forecast: list[float], stock_on_hand: float, setting: Setting) -> Reorder:
    """Reorder quantity for one product in one branch. `forecast` = daily forecast from tomorrow."""
    stock = max(0.0, float(stock_on_hand))
    days = max(0, int(setting.delivery_days))
    window = max(COVER_WINDOW, days)
    ahead = [max(0.0, float(v)) for v in forecast]
    if len(ahead) < window:  # repeat the last value if the forecast is shorter
        ahead = ahead + [ahead[-1] if ahead else 0.0] * (window - len(ahead))
    daily = sum(ahead[:window]) / window
    during = sum(ahead[:days])
    if setting.safety_qty is not None:
        safety = float(setting.safety_qty)
    else:
        safety = float(setting.safety_days or 0) * daily
    need = during + safety - stock
    qty = math.ceil(round(need, 6)) if need > 0 else 0
    cover = stock / daily if daily > 0 else None
    return Reorder(
        stock_on_hand=stock,
        daily_forecast=round(daily, 4),
        delivery_days=days,
        forecast_during_delivery=round(during, 4),
        safety_stock=round(safety, 4),
        reorder_qty=qty,
        days_of_cover=round(cover, 2) if cover is not None else None,
        reason=reason_text(stock, cover, days, qty, round(safety, 1)),
    )


def velocity_classes(per_day: dict[str, float]) -> dict[str, str]:
    """Top 20% by units per day = fast, bottom 30% = slow, the rest = middle."""
    ranked = sorted(per_day, key=lambda k: (-per_day[k], k))
    n = len(ranked)
    fast = math.ceil(n * FAST_SHARE - 1e-9)
    slow = math.ceil(n * SLOW_SHARE - 1e-9)
    out = {}
    for i, key in enumerate(ranked):
        if i < fast:
            out[key] = "fast"
        elif i >= n - slow:
            out[key] = "slow"
        else:
            out[key] = "middle"
    return out
