"""Association rules and bundles from frequent item sets.

For a rule A -> B (A and B are sets of products, and A u B is a frequent item set):
    support    = share of bills that contain A and B
    confidence = support(A u B) / support(A)        "of bills with A, how many also have B"
    lift       = confidence / support(B)            "how much more often than by chance"
"""

from dataclasses import dataclass
from itertools import combinations

import pandas as pd

MAX_RULES = 5_000  # stored per run (ADR 0015)
MAX_ITEMSETS = 1_000
MIN_BILLS = 500  # fewer bills in the period: "not enough data"


@dataclass(frozen=True)
class Thresholds:
    min_support: float
    min_confidence: float
    min_lift: float


MODES: dict[str, Thresholds] = {
    "strong": Thresholds(0.02, 0.50, 1.5),
    "medium": Thresholds(0.01, 0.30, 1.2),
    "all": Thresholds(0.005, 0.20, 1.0),
}


@dataclass
class Rule:
    antecedent: tuple[str, ...]
    consequent: tuple[str, ...]
    support: float
    confidence: float
    lift: float
    bills_count: int


@dataclass
class Bundle:
    products: tuple[str, ...]
    support: float
    lift: float
    bills_count: int


def _support_table(itemsets: pd.DataFrame) -> dict[frozenset[str], float]:
    return {
        frozenset(s): float(v)
        for s, v in zip(itemsets["itemsets"], itemsets["support"], strict=True)
    }


def make_rules(itemsets: pd.DataFrame, n_bills: int, thresholds: Thresholds) -> list[Rule]:
    """All rules that pass the thresholds, best first (lift, then confidence)."""
    support = _support_table(itemsets)
    rules = []
    for items, items_support in support.items():
        if len(items) < 2 or items_support < thresholds.min_support:
            continue
        for size in range(1, len(items)):
            for antecedent in combinations(sorted(items), size):
                ante = frozenset(antecedent)
                cons = items - ante
                confidence = items_support / support[ante]
                lift = confidence / support[cons]
                if confidence >= thresholds.min_confidence and lift >= thresholds.min_lift:
                    rules.append(
                        Rule(
                            antecedent=tuple(sorted(ante)),
                            consequent=tuple(sorted(cons)),
                            support=items_support,
                            confidence=confidence,
                            lift=lift,
                            bills_count=round(items_support * n_bills),
                        )
                    )
    rules.sort(key=lambda r: (r.lift, r.confidence, r.support), reverse=True)
    return rules


def make_bundles(itemsets: pd.DataFrame, n_bills: int, min_lift: float = 1.0) -> list[Bundle]:
    """Item sets of 2 or 3 products. Lift here = support / (product of single supports)."""
    support = _support_table(itemsets)
    bundles = []
    for items, items_support in support.items():
        if len(items) < 2:
            continue
        expected = 1.0
        for item in items:
            expected *= support[frozenset([item])]
        lift = items_support / expected
        if lift >= min_lift:
            bundles.append(
                Bundle(tuple(sorted(items)), items_support, lift, round(items_support * n_bills))
            )
    bundles.sort(key=lambda b: (b.lift, b.support), reverse=True)
    return bundles
