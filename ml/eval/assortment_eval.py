"""Evaluate Assortment recommendations: FP-Growth rules vs. a most-popular baseline.

Dataset (first one found):
  1. Instacart Market Basket Analysis  ml/data/instacart/order_products__prior.csv
  2. UCI Online Retail II              ml/data/online_retail_ii/online_retail_II.xlsx (or a .csv)
  3. Retailyst demo data               ml/data/demo/sales.csv (python tools/make_demo_data.py)

Method:
  - Shuffle bills (seed 42) and hold out 20% as test bills.
  - Mine FP-Growth item sets and rules on the other 80%.
  - For every test bill with at least 2 products, hide one product (chosen at random) and
    recommend 5 products from the rules, using the rest of the bill.
  - Baseline: the 5 most sold products in the training bills, minus products already in the bill.
  - HitRate@5 = share of test bills whose hidden product is in the 5 recommendations.
    Precision@5 = hits / 5. Recall@5 = hits / 1 (one hidden product), so it equals HitRate@5.
  - Also time FP-Growth vs Apriori on the same training bills.

Run from the repo root:  python ml/eval/assortment_eval.py
Options: --min-support 0.005  --max-bills 200000  --no-db (do not save to model_runs)
Results: printed, saved in model_runs (if DATABASE_URL works) and written to
assortment_app/docs/results.md.
"""

import argparse
import csv
import random
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from assortment_app.backend.mining import mine  # noqa: E402
from assortment_app.backend.rules import Thresholds, make_rules  # noqa: E402

DATA = ROOT / "ml" / "data"
RESULTS = ROOT / "assortment_app" / "docs" / "results.md"
K = 5
SEED = 42


# ---------- Datasets ----------


def load_instacart(max_bills: int) -> tuple[str, list[frozenset[str]]]:
    baskets: dict[str, set[str]] = defaultdict(set)
    with open(DATA / "instacart" / "order_products__prior.csv", newline="") as f:
        for row in csv.DictReader(f):
            if row["order_id"] not in baskets and len(baskets) >= max_bills:
                continue
            baskets[row["order_id"]].add(row["product_id"])
    return "Instacart Market Basket Analysis (prior orders)", [
        frozenset(b) for b in baskets.values()
    ]


def online_retail_folder() -> Path | None:
    """ml/data/online_retail_ii/ (the old name ml/data/online_retail/ still works)."""
    for name in ("online_retail_ii", "online_retail"):
        folder = DATA / name
        if folder.exists() and (any(folder.glob("*.csv")) or any(folder.glob("*.xlsx"))):
            return folder
    return None


def load_online_retail(max_bills: int) -> tuple[str, list[frozenset[str]]]:
    folder = online_retail_folder()
    path = next(iter(sorted(folder.glob("*.csv"))), None)
    if path:
        with open(path, encoding="utf-8-sig", errors="replace", newline="") as f:
            rows = list(csv.DictReader(f))
    else:
        import pandas as pd

        # The UCI file has two sheets (2009-2010 and 2010-2011): read both.
        sheets = pd.read_excel(
            next(iter(sorted(folder.glob("*.xlsx")))), sheet_name=None, dtype=str
        )
        rows = pd.concat(sheets.values(), ignore_index=True).to_dict("records")
    baskets: dict[str, set[str]] = defaultdict(set)
    for row in rows:
        invoice = str(row.get("Invoice") or row.get("InvoiceNo") or "")
        if not invoice or invoice.startswith("C"):  # C = cancelled (refund)
            continue
        if float(str(row.get("Quantity") or 0) or 0) <= 0:
            continue
        if invoice not in baskets and len(baskets) >= max_bills:
            continue
        baskets[invoice].add(str(row.get("StockCode")))
    return "UCI Online Retail II", [frozenset(b) for b in baskets.values()]


def load_demo(max_bills: int) -> tuple[str, list[frozenset[str]]]:
    baskets: dict[tuple, set[str]] = defaultdict(set)
    with open(DATA / "demo" / "sales.csv", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row["Refund"] or not row["Bill No"] or "BAD" in row["Bill No"]:
                continue
            try:
                if float(row["Qty"]) <= 0:
                    continue
            except ValueError:
                continue
            key = (row["Branch"], row["Bill No"])
            if key not in baskets and len(baskets) >= max_bills:
                continue
            baskets[key].add(row["SKU"])
    return "Retailyst demo data (tools/make_demo_data.py, seed 42)", [
        frozenset(b) for b in baskets.values()
    ]


def load_dataset(max_bills: int, dataset: str = "auto") -> tuple[str, list[frozenset[str]]]:
    found = {
        "instacart": (DATA / "instacart" / "order_products__prior.csv").exists(),
        "online_retail_ii": online_retail_folder() is not None,
        "demo": (DATA / "demo" / "sales.csv").exists(),
    }
    loaders = {
        "instacart": load_instacart,
        "online_retail_ii": load_online_retail,
        "demo": load_demo,
    }
    if dataset != "auto":
        if not found[dataset]:
            sys.exit(f"{dataset} not found. Check with: python ml/eval/check_datasets.py")
        return loaders[dataset](max_bills)
    for name in ("instacart", "online_retail_ii", "demo"):
        if found[name]:
            return loaders[name](max_bills)
    sys.exit("No dataset found. Run: python tools/make_demo_data.py (see ml/README.md).")


# ---------- Recommenders ----------


class RuleRecommender:
    """Score each candidate by the best confidence of a rule whose left side is in the bill."""

    def __init__(self, rules):
        self.by_antecedent = defaultdict(list)
        for r in rules:
            if len(r.consequent) == 1:
                self.by_antecedent[r.antecedent].append((r.consequent[0], r.confidence, r.lift))

    def recommend(self, items: frozenset[str], k: int = K) -> list[str]:
        scores: dict[str, tuple[float, float]] = {}
        sorted_items = sorted(items)
        for size in (1, 2):
            for i in range(len(sorted_items)):
                for j in range(i + 1, len(sorted_items)) if size == 2 else [None]:
                    key = (sorted_items[i],) if j is None else (sorted_items[i], sorted_items[j])
                    for product, confidence, lift in self.by_antecedent.get(key, []):
                        if product in items:
                            continue
                        best = scores.get(product, (0.0, 0.0))
                        scores[product] = max(best, (confidence, lift))
        ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
        return [product for product, _ in ranked[:k]]


class PopularRecommender:
    def __init__(self, train: list[frozenset[str]]):
        counts = Counter(item for basket in train for item in basket)
        self.ranked = [item for item, _ in counts.most_common()]

    def recommend(self, items: frozenset[str], k: int = K) -> list[str]:
        result = []
        for item in self.ranked:
            if item not in items:
                result.append(item)
                if len(result) == k:
                    break
        return result


class HybridRecommender:
    """Rules first; fill the empty places with popular products."""

    def __init__(self, rules: RuleRecommender, popular: PopularRecommender):
        self.rules, self.popular = rules, popular

    def recommend(self, items: frozenset[str], k: int = K) -> list[str]:
        result = self.rules.recommend(items, k)
        for item in self.popular.recommend(items | frozenset(result), k):
            if len(result) == k:
                break
            result.append(item)
        return result


def evaluate(recommender, cases) -> dict:
    hits = sum(1 for rest, hidden in cases if hidden in recommender.recommend(rest))
    n = len(cases)
    return {
        "hit_rate_at_5": hits / n,
        "precision_at_5": hits / (n * K),
        "recall_at_5": hits / n,
        "test_cases": n,
    }


# ---------- Main ----------


def save_model_runs(rows: list[dict]) -> bool:
    try:
        from core.backend.database import SessionLocal
        from core.backend.models import ModelRun

        with SessionLocal() as db:
            db.add_all(ModelRun(**row) for row in rows)
            db.commit()
        return True
    except Exception as exc:  # no database configured or reachable
        print(f"Not saved to model_runs: {type(exc).__name__}: {str(exc)[:120]}")
        return False


def write_results(info: dict, table: list[tuple], timing: dict, saved: bool) -> None:
    lines = [
        "# Assortment – evaluation results",
        "",
        'Purpose: how well "bought together" recommendations work, compared with a simple baseline.',
        "",
        f"Date: {info['date']}. Saved in `model_runs`: {'yes' if saved else 'no (no database)'}.",
        "",
        "## Setup",
        "",
        "| Item | Value |",
        "|------|-------|",
        f"| Dataset | {info['dataset']} |",
        f"| Bills used | {info['bills']:,} (train {info['train']:,}, test {info['test']:,}) |",
        f"| Test cases (test bills with 2+ products, one product hidden) | {info['cases']:,} |",
        f"| Mining | FP-Growth, min support {info['min_support']:.2%}, item sets up to 3 products |",
        f"| Rules kept for recommending | min confidence {info['min_confidence']:.0%}, min lift {info['min_lift']} |",
        f"| Rules found | {info['rules']:,} |",
        f"| Random seed | {SEED} |",
        "",
        "## Results (top 5 recommendations)",
        "",
        "| Method | HitRate@5 | Precision@5 | Recall@5 |",
        "|--------|-----------|-------------|----------|",
    ]
    for name, m in table:
        lines.append(
            f"| {name} | {m['hit_rate_at_5']:.3f} | {m['precision_at_5']:.3f} | {m['recall_at_5']:.3f} |"
        )
    lines += [
        "",
        "- One product is hidden per test bill, so Recall@5 equals HitRate@5, and Precision@5 = HitRate@5 / 5.",
        "- **FP-Growth rules** recommend only products that a rule links to the bill, so some bills get fewer than 5.",
        "- **FP-Growth + popular** fills the empty places with the most popular products.",
        "",
        "## Speed: FP-Growth vs Apriori (same training bills, same min support)",
        "",
        "| Algorithm | Seconds | Item sets |",
        "|-----------|---------|-----------|",
        f"| FP-Growth | {timing['fpgrowth']:.2f} | {timing['itemsets_fp']:,} |",
        f"| Apriori | {timing['apriori']:.2f} | {timing['itemsets_ap']:,} |",
        "",
        f"{timing['note']}",
        "",
        "## Rerun",
        "",
        "```powershell",
        "python tools/make_demo_data.py          # only if you use the demo data",
        "python ml/eval/assortment_eval.py",
        "```",
        "",
        "To use Instacart or Online Retail II instead, see `ml/README.md`.",
        "",
    ]
    RESULTS.write_text("\n".join(lines), encoding="utf-8", newline="\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate Assortment recommendations.")
    parser.add_argument(
        "--dataset", choices=["auto", "instacart", "online_retail_ii", "demo"], default="auto"
    )
    parser.add_argument("--min-support", type=float, default=0.005)
    parser.add_argument("--min-confidence", type=float, default=0.05)
    parser.add_argument("--min-lift", type=float, default=1.0)
    parser.add_argument("--max-bills", type=int, default=200_000)
    parser.add_argument("--apriori-sample", type=int, default=50_000)
    parser.add_argument("--no-db", action="store_true")
    args = parser.parse_args()

    name, baskets = load_dataset(args.max_bills, args.dataset)
    random.seed(SEED)
    random.shuffle(baskets)
    split = int(len(baskets) * 0.8)
    train, test = baskets[:split], baskets[split:]
    cases = []
    for basket in test:
        if len(basket) >= 2:
            hidden = random.choice(sorted(basket))
            cases.append((basket - {hidden}, hidden))
    print(f"{name}: {len(baskets):,} bills, {len(cases):,} test cases")

    thresholds = Thresholds(args.min_support, args.min_confidence, args.min_lift)
    fp = mine(train, args.min_support, "fpgrowth")
    rules = make_rules(fp.itemsets, fp.n_bills, thresholds)
    sample = train[: args.apriori_sample]
    ap = mine(sample, args.min_support, "apriori")
    fp_same = mine(sample, args.min_support, "fpgrowth") if len(sample) < len(train) else fp
    note = (
        f"Apriori ran on the first {len(sample):,} training bills (it is slow); "
        "FP-Growth time above is on the same sample."
        if len(sample) < len(train)
        else "Both ran on all training bills."
    )
    timing = {
        "fpgrowth": fp_same.seconds,
        "apriori": ap.seconds,
        "itemsets_fp": len(fp_same.itemsets),
        "itemsets_ap": len(ap.itemsets),
        "note": note,
    }

    rule_rec = RuleRecommender(rules)
    popular = PopularRecommender(train)
    table = [
        ("FP-Growth rules", evaluate(rule_rec, cases)),
        ("FP-Growth + popular", evaluate(HybridRecommender(rule_rec, popular), cases)),
        ("Most popular (baseline)", evaluate(popular, cases)),
    ]
    for method, m in table:
        print(
            f"{method:26} HitRate@5={m['hit_rate_at_5']:.3f}  Precision@5={m['precision_at_5']:.3f}"
        )
    print(f"FP-Growth {timing['fpgrowth']:.2f}s vs Apriori {timing['apriori']:.2f}s. {note}")

    info = {
        "date": datetime.now(UTC).strftime("%Y-%m-%d"),
        "dataset": name,
        "bills": len(baskets),
        "train": len(train),
        "test": len(test),
        "cases": len(cases),
        "min_support": args.min_support,
        "min_confidence": args.min_confidence,
        "min_lift": args.min_lift,
        "rules": len(rules),
    }
    params = {k: info[k] for k in ("min_support", "min_confidence", "min_lift", "bills", "cases")}
    rows = [
        {"app": "assortment", "model": model, "dataset": name, "params": params, "metrics": m}
        for model, m in [
            ("fpgrowth_rules", table[0][1]),
            ("fpgrowth_popular", table[1][1]),
            ("most_popular", table[2][1]),
        ]
    ]
    rows.append(
        {
            "app": "assortment",
            "model": "fpgrowth_vs_apriori",
            "dataset": name,
            "params": params,
            "metrics": {k: v for k, v in timing.items() if k != "note"},
        }
    )
    saved = False if args.no_db else save_model_runs(rows)
    write_results(info, table, timing, saved)
    print(f"Wrote {RESULTS.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
