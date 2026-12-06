"""Pricing algorithms without the database: tax, margins, cost changes, elasticity, rules."""

import math
import random
from datetime import date, timedelta

import pytest

from pricing_app.backend.costs import price_to_keep_margin
from pricing_app.backend.elasticity import (
    MIN_PRICE_LEVELS,
    MIN_WEEKS,
    estimate_all,
    fit_elasticity,
    price_levels,
)
from pricing_app.backend.margins import GST_RATE, margin_pct, margin_status, tax_rate
from pricing_app.backend.rules import Rules, apply_rules, round_in_range, rule_violations
from pricing_app.backend.sales import WeekPoint
from pricing_app.backend.suggest import ProductInput, model_price, suggest

INCLUSIVE = tax_rate("inclusive")
START = date(2026, 1, 5)


def weeks(prices: list[float], slope: float, base: float = 1000, noise: float = 0.0, seed=1):
    rng = random.Random(seed)
    return [
        WeekPoint(
            START + timedelta(days=7 * i),
            base * p**slope * math.exp(rng.gauss(0, noise)),
            p,
            False,
        )
        for i, p in enumerate(prices)
    ]


# ---------- Tax and margins ----------


def test_margin_with_tax_inclusive_and_exclusive():
    assert GST_RATE == 0.18
    assert tax_rate("inclusive") == 0.18
    assert tax_rate("exclusive") == 0.0
    # 118 with 18% tax inside = 100 net; cost 80 -> 20% margin.
    assert margin_pct(118, 80, INCLUSIVE) == pytest.approx(20.0)
    # Without tax inside, the whole 118 is the store's: (118 - 80) / 118.
    assert margin_pct(118, 80, 0.0) == pytest.approx(32.2034, abs=1e-3)


def test_margin_status_marks_low_and_negative():
    assert margin_status(25, 10) == "ok"
    assert margin_status(5, 10) == "low"
    assert margin_status(-3, 10) == "negative"
    assert margin_status(None, 10) == "no_cost"


def test_price_to_keep_margin_after_a_cost_rise():
    # Net 100, old cost 80 -> 20% margin. New cost 90 -> net 90 / 0.8 = 112.5 -> 132.75 with tax.
    assert price_to_keep_margin(118, 80, 90, INCLUSIVE) == pytest.approx(132.75)
    # The same as price x new cost / old cost, with or without tax.
    assert price_to_keep_margin(118, 80, 90, 0.0) == pytest.approx(118 * 90 / 80)
    # No margin to keep when the old cost was above the net price.
    assert price_to_keep_margin(100, 120, 130, 0.0) is None


# ---------- Elasticity ----------


def test_elasticity_finds_a_known_slope():
    prices = [100, 95, 105, 110, 90] * 4
    fit = fit_elasticity(weeks(prices, -1.8, noise=0.05, seed=7))
    assert fit is not None and fit.source == "own"
    assert fit.value == pytest.approx(-1.8, abs=0.15)
    assert fit.r2 > 0.8
    assert fit.points == 20


def test_promo_weeks_get_their_own_flag():
    prices = [100, 95, 105, 110, 90] * 4
    points = weeks(prices, -1.2, noise=0.0)
    for p in points[::5]:  # promo weeks sell 50% more at the same price
        p.qty *= 1.5
        p.promo = True
    fit = fit_elasticity(points)
    assert fit.value == pytest.approx(-1.2, abs=1e-6)


def test_too_few_prices_or_weeks_gives_no_own_estimate():
    assert fit_elasticity(weeks([100, 102] * 10, -1.5)) is None  # 2 price levels
    assert price_levels(weeks([100, 102] * 10, -1.5)) == 2
    assert fit_elasticity(weeks([90, 95, 100, 105, 110], -1.5)) is None  # 5 weeks
    assert MIN_WEEKS == 8 and MIN_PRICE_LEVELS == 4


def test_category_average_is_used_when_a_product_has_no_price_changes():
    points = {
        "a": weeks([100, 95, 105, 110, 90] * 3, -2.0),
        "b": weeks([100, 95, 105, 110, 90] * 3, -1.0),
        "flat": weeks([100] * 15, -1.0),
        "alone": weeks([100] * 15, -1.0),
    }
    categories = {"a": "Snacks", "b": "Snacks", "flat": "Snacks", "alone": "Rice"}
    fits = estimate_all(points, categories)
    assert fits["a"].source == "own"
    assert fits["flat"].source == "category"
    assert fits["flat"].value == pytest.approx(-1.5)  # median of -2.0 and -1.0
    assert fits["flat"].r2 is None
    assert "alone" not in fits  # no own estimate in its category


# ---------- Rules: order and rounding ----------


def test_max_change_is_applied_first():
    result = apply_rules(150, 100, 50, Rules(10, 10, "none"), 0.0)
    assert result.price == 110
    assert result.applied == ["max_change"]


def test_min_margin_raises_the_price():
    # Cost 95, min margin 10% -> at least 95 / 0.9 = 105.56.
    result = apply_rules(103, 100, 95, Rules(10, 10, "none"), 0.0)
    assert result.price == pytest.approx(105.56)
    assert result.applied == ["min_margin"]


def test_min_margin_uses_the_net_price_when_prices_include_tax():
    # Cost 85 with 18% tax inside: at least 85 / 0.9 x 1.18 = 111.44; max change 20% allows it.
    result = apply_rules(103, 100, 85, Rules(10, 20, "none"), INCLUSIVE)
    assert result.price == pytest.approx(111.45)
    assert rule_violations(100, result.price, 85, Rules(10, 20, "none"), INCLUSIVE) == []


def test_max_price_caps_the_price():
    result = apply_rules(110, 100, 50, Rules(10, 10, "none"), 0.0, max_price=104)
    assert result.price == 104
    assert result.applied == ["max_price"]


def test_rounding_end_9_and_multiples():
    assert apply_rules(107.3, 100, 50, Rules(10, 10, "end_9"), 0.0).price == 109
    assert apply_rules(107.3, 100, 50, Rules(10, 10, "nearest_5"), 0.0).price == 105
    assert apply_rules(107.3, 100, 50, Rules(10, 10, "nearest_10"), 0.0).price == 110
    assert apply_rules(107.333, 100, 50, Rules(10, 10, "none"), 0.0).price == 107.33


def test_rounding_never_breaks_max_price_or_min_margin():
    # Nearest "ends in 9" is 109, above the max price 108 -> the nearest allowed is 99.
    result = apply_rules(110, 100, 50, Rules(10, 10, "end_9"), 0.0, max_price=108)
    assert result.price == 99
    # Min margin needs 100 (cost 90, 10%); the nearest "ends in 9" (99) is too low -> 109.
    result = apply_rules(103, 100, 90, Rules(10, 10, "end_9"), 0.0)
    assert result.price == 109


def test_no_suggestion_when_the_rules_cannot_all_be_met():
    # Min margin needs 116.67 but prices may only change 10%.
    result = apply_rules(120, 100, 105, Rules(10, 10, "none"), 0.0)
    assert result.price is None and result.conflict == "min_margin_needs_bigger_change"
    # Max price below the min-margin price.
    result = apply_rules(120, 100, 95, Rules(10, 10, "none"), 0.0, max_price=104)
    assert result.price is None and result.conflict == "max_price_below_min_margin"
    # No price ending in 9 between 102.90 and 107.10.
    result = apply_rules(108, 105, 50, Rules(10, 2, "end_9"), 0.0)
    assert result.price is None and result.conflict == "no_rounded_price"


def test_round_in_range_steps_inside_the_range():
    assert round_in_range(10730, 9000, 11000, "end_9") == 10900
    assert round_in_range(10730, 9000, 10800, "end_9") == 9900
    assert round_in_range(10730, 10950, 11000, "nearest_5") == 11000
    assert round_in_range(10730, 10960, 10990, "nearest_10") is None


# ---------- Suggestions ----------


def test_elastic_product_gets_the_profit_best_price():
    # b = -2: best net price = cost x b / (1 + b) = 60 x 2 = 120.
    assert model_price(100, 60, -2.0, 0.0) == pytest.approx(120)
    item = ProductInput("p", "Biscuit", 100, 60, weekly_qty=10)
    outcome = suggest(item, -2.0, "own", Rules(10, 30, "none"), 0.0)
    s = outcome.suggestion
    assert s.suggested_price == 120
    assert s.expected_qty_change_pct == pytest.approx((1.2**-2 - 1) * 100, abs=0.01)
    # Old profit 10 x 40 = 400; new 10 x 1.2^-2 x 60 = 416.67.
    assert s.expected_profit_change == pytest.approx(16.67, abs=0.01)
    assert "react strongly" in s.reason


def test_inelastic_product_gets_a_small_rise_and_positive_slope_gets_none():
    item = ProductInput("p", "Tea", 500, 300, weekly_qty=40)
    s = suggest(item, -0.5, "category", Rules(10, 10, "none"), INCLUSIVE).suggestion
    assert s.suggested_price == 515
    assert s.expected_profit_change > 0
    assert "category average" in s.reason
    assert suggest(item, 0.3, "own", Rules(), INCLUSIVE).skipped == "no_model_price"


def test_changes_under_one_percent_are_skipped():
    item = ProductInput("p", "Tea", 500, 300, weekly_qty=40)
    # Rounding to the nearest 10 turns +3% (515) into 520 or 510; max change 0.5% leaves 500.
    outcome = suggest(item, -0.5, "own", Rules(10, 0.5, "nearest_10"), 0.0)
    assert outcome.suggestion is None and outcome.skipped == "too_small"


def test_no_suggestion_ever_breaks_a_rule():
    """500 random products and rule sets: every suggestion meets every rule."""
    rng = random.Random(2027)
    made = 0
    for _ in range(500):
        current = round(rng.uniform(5, 5000), rng.choice([0, 2]))
        cost = round(current * rng.uniform(0.3, 1.1), 2)
        rules = Rules(
            min_margin_pct=rng.choice([0, 5, 10, 15, 25, 40]),
            max_change_pct=rng.choice([1, 3, 5, 10, 20, 50]),
            rounding=rng.choice(["none", "end_9", "nearest_5", "nearest_10"]),
        )
        rate = rng.choice([0.0, INCLUSIVE])
        max_price = round(current * rng.uniform(0.8, 1.3), 2) if rng.random() < 0.4 else None
        b = rng.uniform(-4, 0.5)
        item = ProductInput("p", "Item", current, cost, rng.uniform(0, 200), max_price)
        s = suggest(item, b, "own", rules, rate).suggestion
        if s is None:
            continue
        made += 1
        assert rule_violations(current, s.suggested_price, cost, rules, rate, max_price) == [], (
            current,
            cost,
            rules,
            rate,
            max_price,
            b,
            s.suggested_price,
        )
        assert abs(s.suggested_price / current - 1) >= 0.01
    assert made > 100  # the check is not empty
