"""Suggested prices from the elasticity, made to follow the owner's rules.

Model price (in net prices, without tax; then tax is added back for the shelf price):
  - elastic (b < -1): the price with the most profit is  cost x b / (1 + b)
  - inelastic (-1 <= b < 0): a small rise of INELASTIC_STEP (3%)
  - b >= 0: no suggestion (the data does not show sales falling when the price goes up)
Then the rules (rules.py): max change, min margin, max price, rounding.

Expected effect: new weekly qty = old weekly qty x (new price / old price) ^ b.
Expected profit change per week
    = new qty x (new net price - cost) - old qty x (old net price - cost).
Changes under MIN_CHANGE_PCT (1%) are not suggested.
"""

from dataclasses import dataclass

from pricing_app.backend.margins import gross_price, net_price
from pricing_app.backend.rules import ROUNDING_LABELS, Rules, apply_rules

INELASTIC_STEP = 0.03
MIN_CHANGE_PCT = 1.0


@dataclass
class ProductInput:
    product_id: str
    name: str
    current_price: float
    cost: float
    weekly_qty: float
    max_price: float | None = None


@dataclass
class Suggestion:
    product_id: str
    current_price: float
    cost: float
    suggested_price: float
    elasticity: float
    source: str
    reason: str
    expected_qty_change_pct: float
    expected_profit_change: float
    applied: list[str]


@dataclass
class Outcome:
    suggestion: Suggestion | None
    skipped: str | None = None  # why there is none: no_model_price, rule conflict, too_small


def model_price(current: float, cost: float, b: float, rate: float) -> float | None:
    if b < -1:
        return gross_price(cost * b / (1 + b), rate)
    if b < 0:
        return current * (1 + INELASTIC_STEP)
    return None


def money(value: float, currency: str) -> str:
    text = f"{value:,.0f}" if abs(value - round(value)) < 0.005 else f"{value:,.2f}"
    return f"{currency} {text}"


def _reason(
    p: ProductInput,
    new: float,
    b: float,
    source: str,
    qty_change: float,
    rules: Rules,
    applied: list[str],
    currency: str,
) -> str:
    direction = "higher" if new > p.current_price else "lower"
    change = abs(new / p.current_price - 1) * 100
    if b < -1:
        text = (
            f"Sales of this product react strongly to price (elasticity {b:.2f}). "
            f"A {change:.1f}% {direction} price of {money(new, currency)} should earn more profit"
        )
    else:
        text = (
            f"Sales of this product hardly change with price (elasticity {b:.2f}). "
            f"A {change:.1f}% {direction} price of {money(new, currency)} should earn more profit"
        )
    sales_word = "more" if qty_change > 0 else "fewer"
    text += f", with about {abs(qty_change):.1f}% {sales_word} units sold."
    if source == "category":
        text += (
            " Based on the category average, because this product's price"
            " has not changed enough to measure it."
        )
    notes = {
        "max_change": f"Limited by your max change of {rules.max_change_pct:g}%.",
        "min_margin": f"Raised to keep your minimum margin of {rules.min_margin_pct:g}%.",
        "max_price": f"Kept at your max price of {money(p.max_price or 0, currency)}.",
        "rounded": f"Rounded ({ROUNDING_LABELS[rules.rounding]}).",
    }
    extra = [notes[a] for a in applied if a in notes]
    return " ".join([text, *extra])


def suggest(
    p: ProductInput,
    b: float,
    source: str,
    rules: Rules,
    rate: float,
    currency: str = "PKR",
) -> Outcome:
    """One product's suggestion, or the reason there is none."""
    if p.current_price <= 0 or p.cost <= 0:
        return Outcome(None, "no_price_or_cost")
    target = model_price(p.current_price, p.cost, b, rate)
    if target is None:
        return Outcome(None, "no_model_price")
    result = apply_rules(target, p.current_price, p.cost, rules, rate, p.max_price)
    if result.price is None:
        return Outcome(None, result.conflict)
    new = result.price
    if abs(new / p.current_price - 1) * 100 < MIN_CHANGE_PCT:
        return Outcome(None, "too_small")

    ratio = new / p.current_price
    new_qty = p.weekly_qty * ratio**b
    old_profit = p.weekly_qty * (net_price(p.current_price, rate) - p.cost)
    new_profit = new_qty * (net_price(new, rate) - p.cost)
    profit_change = new_profit - old_profit
    if profit_change < 0 and "min_margin" not in result.applied:
        return Outcome(None, "no_profit_gain")
    qty_change = (ratio**b - 1) * 100
    return Outcome(
        Suggestion(
            product_id=p.product_id,
            current_price=p.current_price,
            cost=p.cost,
            suggested_price=new,
            elasticity=b,
            source=source,
            reason=_reason(p, new, b, source, qty_change, rules, result.applied, currency),
            expected_qty_change_pct=round(qty_change, 2),
            expected_profit_change=round(profit_change, 2),
            applied=result.applied,
        )
    )
