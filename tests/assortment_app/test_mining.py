"""Mining on tiny hand-made baskets with known support, confidence and lift (no database)."""

import pytest

from assortment_app.backend.mining import mine, one_hot
from assortment_app.backend.rules import MODES, Thresholds, make_bundles, make_rules

# 10 bills: A and B together 3 times, A alone once, B alone once, C alone 5 times.
#   support(A) = 0.4, support(B) = 0.4, support(A,B) = 0.3
#   A -> B: confidence = 0.3 / 0.4 = 0.75, lift = 0.75 / 0.4 = 1.875
BASKETS = (
    [frozenset({"A", "B"})] * 3 + [frozenset({"A"}), frozenset({"B"})] + [frozenset({"C"})] * 5
)
EVERYTHING = Thresholds(0.01, 0.0, 0.0)


def test_supports_are_shares_of_all_bills():
    result = mine(BASKETS, 0.1)
    supports = {
        frozenset(s): v
        for s, v in zip(result.itemsets["itemsets"], result.itemsets["support"], strict=True)
    }
    assert supports[frozenset({"A"})] == pytest.approx(0.4)
    assert supports[frozenset({"A", "B"})] == pytest.approx(0.3)
    assert result.n_bills == 10


def test_rule_confidence_and_lift():
    result = mine(BASKETS, 0.1)
    rules = {(r.antecedent, r.consequent): r for r in make_rules(result.itemsets, 10, EVERYTHING)}

    a_to_b = rules[(("A",), ("B",))]
    assert a_to_b.support == pytest.approx(0.3)
    assert a_to_b.confidence == pytest.approx(0.75)
    assert a_to_b.lift == pytest.approx(1.875)
    assert a_to_b.bills_count == 3


def _as_set(frame):
    pairs = zip(frame["itemsets"], frame["support"], strict=True)
    return {(frozenset(items), round(support, 6)) for items, support in pairs}


def test_fpgrowth_and_apriori_find_the_same_itemsets():
    fp = mine(BASKETS, 0.1, "fpgrowth").itemsets
    ap = mine(BASKETS, 0.1, "apriori").itemsets
    assert _as_set(fp) == _as_set(ap)


def test_products_below_min_support_are_dropped_first():
    table = one_hot(BASKETS, min_support=0.45)
    assert list(table.columns) == ["C"]  # only C reaches 45% of bills


def test_thresholds_filter_rules():
    result = mine(BASKETS, 0.1)
    assert make_rules(result.itemsets, 10, Thresholds(0.1, 0.8, 1.0)) == []  # confidence 0.75 < 0.8
    assert make_rules(result.itemsets, 10, Thresholds(0.1, 0.5, 2.0)) == []  # lift 1.875 < 2
    assert len(make_rules(result.itemsets, 10, Thresholds(0.1, 0.5, 1.5))) == 2  # A->B and B->A


def test_modes_have_the_documented_thresholds():
    assert MODES["strong"] == Thresholds(0.02, 0.50, 1.5)
    assert MODES["medium"] == Thresholds(0.01, 0.30, 1.2)
    assert MODES["all"] == Thresholds(0.005, 0.20, 1.0)


def test_bundles_use_lift_over_chance():
    result = mine(BASKETS, 0.1)
    bundles = make_bundles(result.itemsets, 10)
    assert [b.products for b in bundles] == [("A", "B")]
    assert bundles[0].lift == pytest.approx(0.3 / (0.4 * 0.4))


def test_rules_are_ranked_by_lift_then_confidence():
    baskets = [frozenset({"A", "B"})] * 2 + [frozenset({"A", "C"})] * 4 + [frozenset({"C"})] * 4
    result = mine(baskets, 0.1)
    rules = make_rules(result.itemsets, len(baskets), EVERYTHING)
    lifts = [r.lift for r in rules]
    assert lifts == sorted(lifts, reverse=True)
