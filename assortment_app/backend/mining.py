"""Frequent item sets with FP-Growth (main) or Apriori (baseline), from mlxtend.

Products below the minimum support are dropped first, then the baskets become a sparse
one-hot table (one row per bill, one column per product). Item sets have at most 3 products.
"""

import time
from collections import Counter
from dataclasses import dataclass

import pandas as pd
from mlxtend.frequent_patterns import apriori, fpgrowth
from scipy.sparse import csr_matrix

MAX_LEN = 3
ALGORITHMS = {"fpgrowth": fpgrowth, "apriori": apriori}


@dataclass
class MiningResult:
    itemsets: pd.DataFrame  # columns: support, itemsets (frozenset of product IDs)
    n_bills: int
    n_items: int
    seconds: float


def one_hot(baskets: list[frozenset[str]], min_support: float) -> pd.DataFrame:
    """Sparse True/False table. Only products that reach min_support on their own are kept."""
    n_bills = len(baskets)
    counts = Counter(item for basket in baskets for item in basket)
    keep = sorted(item for item, n in counts.items() if n / n_bills >= min_support)
    column = {item: i for i, item in enumerate(keep)}
    rows, cols = [], []
    for row, basket in enumerate(baskets):
        for item in basket:
            if item in column:
                rows.append(row)
                cols.append(column[item])
    matrix = csr_matrix(([True] * len(rows), (rows, cols)), shape=(n_bills, len(keep)), dtype=bool)
    return pd.DataFrame.sparse.from_spmatrix(matrix, columns=keep)


def mine(
    baskets: list[frozenset[str]], min_support: float, algorithm: str = "fpgrowth"
) -> MiningResult:
    started = time.perf_counter()
    table = one_hot(baskets, min_support)
    if table.shape[1] == 0:
        itemsets = pd.DataFrame({"support": [], "itemsets": []})
    else:
        itemsets = ALGORITHMS[algorithm](
            table, min_support=min_support, use_colnames=True, max_len=MAX_LEN
        )
    return MiningResult(
        itemsets=itemsets,
        n_bills=len(baskets),
        n_items=table.shape[1],
        seconds=time.perf_counter() - started,
    )
