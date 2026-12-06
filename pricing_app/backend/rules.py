"""The owner's price rules and how a suggested price is made to follow them.

Rules are applied IN THIS ORDER to the price the model wants (all prices are shelf prices):
  1. max change %   - the new price stays within +/- max_change_pct of the current price
  2. min margin     - the new price keeps at least min_margin_pct margin (on the net price)
  3. max price      - the new price is not above the product's max price (if the owner set one)
  4. rounding       - the new price ends in 9, or is a multiple of 5 or 10 (or whole paisa)

First we work out the range of prices that meet rules 1-3: [lowest, highest]. If that range is
empty (for example the minimum margin needs a bigger rise than the max change allows), there is
NO suggestion: we never suggest a price that breaks a rule. These products are counted as
"rule conflicts" and still show in the margin view.

Rounding never breaks rules 1-3: we round to the nearest allowed price; if that falls outside
[lowest, highest], we step to the nearest rounded price inside the range. If no rounded price
fits in the range, there is no suggestion (also a rule conflict).

All checks run in whole paisa (cents) so that the saved 2-decimal price meets every rule.
"""

import math
from dataclasses import dataclass, field
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from pricing_app.backend.margins import net_price
from pricing_app.backend.models import ROUNDING_MODES, PriceRule, PriceRuleMaxPrice

# (step, offset) in paisa: allowed prices are offset + k * step.
GRID: dict[str, tuple[int, int]] = {
    "none": (1, 0),
    "end_9": (1000, 900),  # 9, 19, 29, ... 149, 159
    "nearest_5": (500, 0),
    "nearest_10": (1000, 0),
}
ROUNDING_LABELS = {
    "none": "no rounding",
    "end_9": "ends in 9",
    "nearest_5": "nearest 5",
    "nearest_10": "nearest 10",
}
EPS = 1e-6
# Why there is no suggestion when the rules cannot all be met.
CONFLICTS = (
    "min_margin_needs_bigger_change",
    "max_price_below_min_margin",
    "max_price_needs_bigger_change",
    "no_rounded_price",
)


@dataclass(frozen=True)
class Rules:
    min_margin_pct: float = 10.0
    max_change_pct: float = 10.0
    rounding: str = "none"


@dataclass
class RuleResult:
    price: float | None  # None = no price meets every rule
    applied: list[str] = field(default_factory=list)  # max_change, min_margin, max_price, rounded
    conflict: str | None = None  # why there is no price


def load_rules(db: Session, store_id) -> Rules:
    row = db.get(PriceRule, store_id)
    if row is None:
        return Rules()
    return Rules(float(row.min_margin_pct), float(row.max_change_pct), row.rounding)


def load_max_prices(db: Session, store_id) -> dict[str, float]:
    rows = db.execute(
        select(PriceRuleMaxPrice.product_id, PriceRuleMaxPrice.max_price).where(
            PriceRuleMaxPrice.store_id == store_id
        )
    )
    return {str(pid): float(price) for pid, price in rows}


def min_margin_price(cost: float, min_margin_pct: float, rate: float) -> float:
    """Lowest shelf price with at least the minimum margin: cost / (1 - m), plus tax."""
    return cost / (1 - min_margin_pct / 100) * (1 + rate)


def _to_cents_up(value: float) -> int:
    return math.ceil(value * 100 - EPS)


def _to_cents_down(value: float) -> int:
    return math.floor(value * 100 + EPS)


def allowed_range(
    current: float, cost: float, rules: Rules, rate: float, max_price: float | None
) -> tuple[int, int]:
    """[lowest, highest] price in paisa that meets max change, min margin and max price."""
    change = rules.max_change_pct / 100
    low = max(current * (1 - change), min_margin_price(cost, rules.min_margin_pct, rate))
    high = current * (1 + change)
    if max_price is not None:
        high = min(high, max_price)
    return max(1, _to_cents_up(low)), _to_cents_down(high)


def round_in_range(cents: int, low: int, high: int, mode: str) -> int | None:
    """The allowed rounded price nearest to `cents` inside [low, high], or None."""
    step, offset = GRID[mode]
    first = offset + math.ceil((low - offset) / step) * step
    last = offset + math.floor((high - offset) / step) * step
    first = max(first, offset if offset else step)  # prices above zero
    if first > last:
        return None
    nearest = offset + round((cents - offset) / step) * step
    return min(max(nearest, first), last)


def apply_rules(
    target: float,
    current: float,
    cost: float,
    rules: Rules,
    rate: float,
    max_price: float | None = None,
) -> RuleResult:
    """Make the model's price follow the rules, in the fixed order (see the module text)."""
    low, high = allowed_range(current, cost, rules, rate, max_price)
    if low > high:
        floor_cents = _to_cents_up(min_margin_price(cost, rules.min_margin_pct, rate))
        if max_price is not None and floor_cents > _to_cents_down(max_price):
            return RuleResult(None, conflict="max_price_below_min_margin")
        if max_price is not None and _to_cents_down(max_price) < low:
            return RuleResult(None, conflict="max_price_needs_bigger_change")
        return RuleResult(None, conflict="min_margin_needs_bigger_change")

    applied: list[str] = []
    price = target
    change = rules.max_change_pct / 100
    if price > current * (1 + change):
        price = current * (1 + change)
        applied.append("max_change")
    elif price < current * (1 - change):
        price = current * (1 - change)
        applied.append("max_change")
    floor_price = min_margin_price(cost, rules.min_margin_pct, rate)
    if price < floor_price:
        price = floor_price
        applied.append("min_margin")
    if max_price is not None and price > max_price:
        price = max_price
        applied.append("max_price")

    cents = min(max(round(price * 100), low), high)
    rounded = round_in_range(cents, low, high, rules.rounding)
    if rounded is None:
        return RuleResult(None, applied, conflict="no_rounded_price")
    if rules.rounding != "none":
        applied.append("rounded")
    return RuleResult(rounded / 100, applied)


def rule_violations(
    current: float,
    new: float,
    cost: float,
    rules: Rules,
    rate: float,
    max_price: float | None = None,
) -> list[str]:
    """Every rule a price breaks (empty list = it follows all rules). Used by tests and the
    evaluation to check every suggestion."""
    broken = []
    cents = round(new * 100)
    if abs(new * 100 - cents) > EPS * 100:
        broken.append("not_whole_paisa")
    if abs(new - current) > current * rules.max_change_pct / 100 + 1e-9:
        broken.append("max_change")
    net = net_price(new, rate)
    if net <= 0 or (net - cost) / net * 100 < rules.min_margin_pct - 1e-9:
        broken.append("min_margin")
    if max_price is not None and new > max_price + 1e-9:
        broken.append("max_price")
    step, offset = GRID[rules.rounding]
    if (cents - offset) % step != 0:
        broken.append("rounding")
    return broken


def validate_rules(min_margin_pct: float, max_change_pct: float, rounding: str) -> None:
    if not 0 <= min_margin_pct < 100:
        raise ValueError("Minimum margin must be from 0 to 99.99%.")
    if not 0 < max_change_pct <= 100:
        raise ValueError("Max change must be more than 0 and at most 100%.")
    if rounding not in ROUNDING_MODES:
        raise ValueError("Unknown rounding.")


def as_decimal(value: float) -> Decimal:
    return Decimal(str(round(value, 2)))
