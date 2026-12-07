"""Show which evaluation datasets are on this PC and which are missing.

Run from the repo root:
    python ml/eval/check_datasets.py

Download steps and links: INTEGRATIONS.md, section "Datasets". Dataset files are git-ignored:
never commit them.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "ml" / "data"

# name, used by, folders (first one is the right one), needed files (a tuple = one of them),
# evaluation command
DATASETS = [
    (
        "Instacart Market Basket Analysis",
        "Assortment",
        ["instacart"],
        ["order_products__prior.csv", "products.csv"],
        "python ml/eval/assortment_eval.py --dataset instacart",
    ),
    (
        "UCI Online Retail II",
        "Assortment (second test)",
        ["online_retail_ii", "online_retail"],
        [("online_retail_II.xlsx", "*.xlsx", "*.csv")],
        "python ml/eval/assortment_eval.py --dataset online_retail_ii",
    ),
    (
        "M5 Forecasting - Accuracy",
        "Stock",
        ["m5"],
        [
            ("sales_train_evaluation.csv", "sales_train_validation.csv"),
            "calendar.csv",
            "sell_prices.csv",
        ],
        "python ml/eval/stock_eval.py --dataset m5",
    ),
    (
        "dunnhumby The Complete Journey",
        "Pricing",
        ["dunnhumby"],
        ["transaction_data.csv", "product.csv"],
        "python ml/eval/pricing_eval.py",
    ),
    (
        "Retailyst demo data",
        "All apps (fallback, demo store)",
        ["demo"],
        ["sales.csv", "products.csv", "stock.csv", "summary.json"],
        "python tools/make_demo_data.py  (makes it)",
    ),
]


def find(folder: Path, need) -> Path | None:
    """need is a file name, or a tuple of names / patterns where one is enough."""
    for pattern in need if isinstance(need, tuple) else (need,):
        match = next(iter(sorted(folder.glob(pattern))), None)
        if match:
            return match
    return None


def size(path: Path) -> str:
    mb = path.stat().st_size / 1_000_000
    return f"{mb:,.0f} MB" if mb >= 1 else f"{mb * 1000:,.0f} KB"


def check(name, used_by, folders, files, command) -> bool:
    folder = next((DATA / f for f in folders if (DATA / f).exists()), DATA / folders[0])
    found, missing = [], []
    for need in files:
        path = find(folder, need) if folder.exists() else None
        if path:
            found.append(f"{path.name} ({size(path)})")
        else:
            options = need if isinstance(need, tuple) else (need,)
            missing.append(" or ".join(o.replace("*", "any ") for o in options))
    ok = not missing
    print(f"[{'FOUND  ' if ok else 'MISSING'}] {name} - used by {used_by}")
    print(f"          folder: {folder.relative_to(ROOT).as_posix()}/")
    if found:
        print(f"          found:   {', '.join(found)}")
    if missing:
        print(f"          missing: {', '.join(missing)}")
    else:
        print(f"          run:     {command}")
    return ok


def main() -> int:
    print(f"Datasets in {DATA.relative_to(ROOT).as_posix()}/\n")
    results = [check(*dataset) for dataset in DATASETS]
    public = results[:4]
    print(f"\n{sum(public)} of {len(public)} public datasets found.", end=" ")
    print("Download steps: INTEGRATIONS.md, section Datasets." if not all(public) else "")
    if not results[-1]:
        print("Demo data missing: run python tools/make_demo_data.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
