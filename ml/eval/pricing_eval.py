"""Evaluate the Pricing app: price sensitivity (log-log) and the owner's rules.

Dataset (first one found):
  1. dunnhumby The Complete Journey  ml/data/dunnhumby/transaction_data.csv (+ product.csv)
  2. Retailyst demo data             ml/data/demo/sales.csv + products.csv (+ summary.json)

Method:
  - One point per product and week: units sold and average shelf price (before line discounts).
  - For every product, find its LATEST price change: the last week whose price differs by 2% or
    more from the week before, with at least 2 weeks at a steady price before and after it.
    The week of the change itself (mixed prices) is left out.
  - Fit the elasticity b on the weeks BEFORE the change only (the same code the app runs:
    pricing_app/backend/elasticity.py). Products without enough price levels before the change
    get the category median of the other products' estimates, as in the app.
  - Predicted change in weekly units = (price after / price before) ^ b - 1, using up to 4 steady
    weeks on each side. Real change = mean units after / mean units before - 1.
  - Report R² of the fits (on the training weeks), the mean absolute error of predicted vs real
    change (percentage points), the share where the direction (up or down) is right, and the
    same error for a "no change" baseline.
  - Demo data only: also compare the elasticity fitted on all weeks with the true elasticity the
    generator used (summary.json).
  - Rule check: for every product with a cost and a price, make a suggestion under 72 rule sets
    (min margin 0/10/25%, max change 5/10/20%, 4 roundings, prices with and without tax) plus a
    random max price for a third of the products, and count suggestions that break any rule.
    dunnhumby has no cost prices, so there the cost is set to 70% of the product's median price.

Run from the repo root:  python ml/eval/pricing_eval.py
Options: --no-db (do not save to model_runs), --max-products 3000 (dunnhumby only)
Results: printed, saved in model_runs (if DATABASE_URL works) and written to
pricing_app/docs/results.md.
"""

import argparse
import csv
import json
import math
import random
import statistics
import sys
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from pricing_app.backend.elasticity import estimate_all, fit_elasticity  # noqa: E402
from pricing_app.backend.margins import GST_RATE  # noqa: E402
from pricing_app.backend.rules import CONFLICTS, Rules, rule_violations  # noqa: E402
from pricing_app.backend.sales import WeekPoint  # noqa: E402
from pricing_app.backend.suggest import ProductInput, suggest  # noqa: E402

DATA = ROOT / "ml" / "data"
RESULTS = ROOT / "pricing_app" / "docs" / "results.md"
SEED = 42
CHANGE = 0.02  # a price change is 2% or more between two weeks
STEADY = 0.01  # weeks within 1% count as the same price
WINDOW = 4  # weeks before and after the change used to compare units sold


class Dataset:
    def __init__(self, name: str):
        self.name = name
        self.weeks: dict[str, list[WeekPoint]] = {}
        self.categories: dict[str, str | None] = {}
        self.names: dict[str, str] = {}
        self.costs: dict[str, float] = {}
        self.prices: dict[str, float] = {}  # current shelf price
        self.true_elasticity: dict[str, float] = {}
        self.cost_note = "cost prices from the data"
        self.end: date | None = None


# ---------- Datasets ----------


def _weekly(lines: dict[str, list[tuple[date, float, float, bool]]], end: date) -> dict:
    """(day, qty, shelf price, discounted) per product -> weekly points counted back from end."""
    out: dict[str, list[WeekPoint]] = {}
    for key, rows in lines.items():
        buckets: dict[int, list[float]] = defaultdict(lambda: [0.0, 0.0, 0.0])
        for day, qty, price, discounted in rows:
            b = buckets[(end - day).days // 7]
            b[0] += qty
            b[1] += qty * price
            b[2] += qty if discounted else 0.0
        points = [
            WeekPoint(end - timedelta(days=w * 7 + 6), q, v / q, d >= 0.5 * q)
            for w, (q, v, d) in buckets.items()
            if q > 0
        ]
        out[key] = sorted(points, key=lambda p: p.week_start)
    return out


def _mode_price(rows: list[tuple[date, float, float, bool]], end: date) -> float | None:
    since = end - timedelta(days=27)
    totals: dict[float, float] = defaultdict(float)
    for day, qty, price, _ in rows:
        if day >= since:
            totals[round(price, 2)] += qty
    return max(totals, key=lambda p: totals[p]) if totals else None


def _number(text: str) -> float:
    return float(text.replace(",", "").strip())


def load_demo() -> Dataset:
    folder = DATA / "demo"
    data = Dataset("Retailyst demo data (tools/make_demo_data.py, seed 42)")
    with open(folder / "products.csv", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            sku = row["SKU"]
            data.names[sku] = row["Product Name"]
            data.categories[sku] = row["Category"] or None
            if row.get("Cost Price"):
                data.costs[sku] = _number(row["Cost Price"])
    lines: dict[str, list] = defaultdict(list)
    with open(folder / "sales.csv", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row["Refund"] or not row["Bill No"] or "BAD" in row["Bill No"]:
                continue
            try:
                day = datetime.strptime(row["Date"].strip(), "%d/%m/%Y %H:%M").date()
                qty = _number(row["Qty"])
                price = _number(row["Price"])
            except ValueError:
                continue
            if qty <= 0 or price <= 0:
                continue
            discount = _number(row["Discount"]) if row["Discount"].strip() else 0.0
            lines[row["SKU"]].append((day, qty, price, discount > 0))
    data.end = max(day for rows in lines.values() for day, *_ in rows)
    data.weeks = _weekly(lines, data.end)
    data.prices = {k: p for k, rows in lines.items() if (p := _mode_price(rows, data.end))}
    summary = folder / "summary.json"
    if summary.exists():
        facts = json.loads(summary.read_text(encoding="utf-8"))
        for item in facts.get("price_change_products", []):
            data.true_elasticity[item["sku"]] = float(item["elasticity"])
    return data


def load_dunnhumby(max_products: int) -> Dataset:
    """The Complete Journey: DAY is a day number, SALES_VALUE is what was paid, RETAIL_DISC and
    COUPON_* are negative discounts. Shelf price = (SALES_VALUE - RETAIL_DISC - COUPON_MATCH_DISC)
    / QUANTITY. The 'loyalty card' discount (RETAIL_DISC) is the promo flag."""
    folder = DATA / "dunnhumby"
    data = Dataset("dunnhumby The Complete Journey")
    first = date(2020, 1, 1)  # DAY 1; the real dates are not given, only the order matters
    with open(folder / "product.csv", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            data.categories[row["PRODUCT_ID"]] = row.get("COMMODITY_DESC") or None
            data.names[row["PRODUCT_ID"]] = (
                f"{row.get('BRAND', '')} {row.get('SUB_COMMODITY_DESC', '')}".strip()
            )
    lines: dict[str, list] = defaultdict(list)
    counts: dict[str, int] = defaultdict(int)
    with open(folder / "transaction_data.csv", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            counts[row["PRODUCT_ID"]] += 1
    keep = {k for k, _ in sorted(counts.items(), key=lambda kv: -kv[1])[:max_products]}
    with open(folder / "transaction_data.csv", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            key = row["PRODUCT_ID"]
            if key not in keep:
                continue
            qty = float(row["QUANTITY"] or 0)
            if qty <= 0:
                continue
            retail = float(row["RETAIL_DISC"] or 0)
            match = float(row.get("COUPON_MATCH_DISC") or 0)
            shelf = (float(row["SALES_VALUE"] or 0) - retail - match) / qty
            if shelf <= 0:
                continue
            day = first + timedelta(days=int(row["DAY"]) - 1)
            lines[key].append((day, qty, shelf, retail < 0))
    data.end = max(day for rows in lines.values() for day, *_ in rows)
    data.weeks = _weekly(lines, data.end)
    data.prices = {k: p for k, rows in lines.items() if (p := _mode_price(rows, data.end))}
    for key, points in data.weeks.items():
        data.costs[key] = round(0.7 * statistics.median(p.price for p in points), 2)
    data.cost_note = "dunnhumby has no cost prices: cost = 70% of the product's median price"
    return data


def load_dataset(max_products: int) -> Dataset:
    if (DATA / "dunnhumby" / "transaction_data.csv").exists():
        return load_dunnhumby(max_products)
    if (DATA / "demo" / "sales.csv").exists():
        return load_demo()
    sys.exit("No dataset found. Run: python tools/make_demo_data.py (see ml/README.md).")


# ---------- Hold-out test of the latest price change ----------


def _same(a: float, b: float, tolerance: float) -> bool:
    return abs(math.log(a / b)) < tolerance


def latest_change(points: list[WeekPoint]) -> tuple[list, list, list] | None:
    """(training weeks, steady weeks before, steady weeks after) for the latest price change."""
    if len(points) < 6:
        return None
    for k in range(len(points) - 1, 0, -1):
        if _same(points[k].price, points[k - 1].price, CHANGE):
            continue
        # Week k-1 is the last old-price week, or a mixed week (change in the middle of it).
        after_start = (
            k + 1
            if k + 1 < len(points) and not _same(points[k].price, points[k + 1].price, STEADY)
            else k
        )
        before_end = k - 1
        if before_end >= 1 and not _same(
            points[before_end].price, points[before_end - 1].price, STEADY
        ):
            before_end -= 1  # mixed week before the change
        before = [points[before_end]]
        for p in reversed(points[:before_end]):
            if len(before) >= WINDOW or not _same(p.price, before[0].price, STEADY):
                break
            before.insert(0, p)
        after = []
        for p in points[after_start:]:
            if len(after) >= WINDOW or (after and not _same(p.price, after[0].price, STEADY)):
                break
            after.append(p)
        if len(before) < 2 or len(after) < 2:
            return None
        # Weeks must be next to each other (no long gap without sales).
        gap = (after[0].week_start - before[-1].week_start).days
        if gap > 21:
            return None
        training = [p for p in points if p.week_start <= before[-1].week_start]
        return training, before, after
    return None


def holdout(data: Dataset, months: str) -> dict:
    cases = {}
    for key, points in data.weeks.items():
        found = latest_change(points)
        if found:
            cases[key] = found
    training = {k: v[0] for k, v in cases.items()}
    fits = estimate_all(training, {k: data.categories.get(k) for k in training}, months)
    rows = []
    for key, (_, before, after) in cases.items():
        fit = fits.get(key)
        if fit is None:
            continue
        p0 = statistics.fmean(p.price for p in before)
        p1 = statistics.fmean(p.price for p in after)
        q0 = statistics.fmean(p.qty for p in before)
        q1 = statistics.fmean(p.qty for p in after)
        predicted = ((p1 / p0) ** fit.value - 1) * 100
        real = (q1 / q0 - 1) * 100
        rows.append(
            {
                "key": key,
                "source": fit.source,
                "b": fit.value,
                "r2": fit.r2,
                "price_change": (p1 / p0 - 1) * 100,
                "predicted": predicted,
                "real": real,
            }
        )
    return {"cases": len(cases), "rows": rows}


def _metrics(rows: list[dict]) -> dict:
    if not rows:
        return {"cases": 0}
    errors = [abs(r["predicted"] - r["real"]) for r in rows]
    baseline = [abs(r["real"]) for r in rows]
    moved = [r for r in rows if abs(r["real"]) >= 1]
    right = [r for r in moved if (r["predicted"] > 0) == (r["real"] > 0)]
    r2 = [r["r2"] for r in rows if r["r2"] is not None]
    return {
        "cases": len(rows),
        "mae_pp": round(statistics.fmean(errors), 2),
        "median_ae_pp": round(statistics.median(errors), 2),
        "baseline_no_change_mae_pp": round(statistics.fmean(baseline), 2),
        "direction_accuracy": round(len(right) / len(moved), 3) if moved else None,
        "direction_cases": len(moved),
        "mean_r2": round(statistics.fmean(r2), 3) if r2 else None,
        "median_r2": round(statistics.median(r2), 3) if r2 else None,
    }


def true_elasticity_check(data: Dataset, months: str) -> dict | None:
    if not data.true_elasticity:
        return None
    rows = []
    for key, truth in data.true_elasticity.items():
        fit = fit_elasticity(data.weeks.get(key, []), months=months)
        if fit:
            rows.append((truth, fit.value, fit.r2))
    if not rows:
        return {"products": len(data.true_elasticity), "fitted": 0}
    errors = [abs(t - b) for t, b, _ in rows]
    same_side = sum(1 for t, b, _ in rows if (t < -1) == (b < -1))
    return {
        "products": len(data.true_elasticity),
        "fitted": len(rows),
        "mae_b": round(statistics.fmean(errors), 3),
        "median_ae_b": round(statistics.median(errors), 3),
        "elastic_vs_inelastic_right": round(same_side / len(rows), 3),
        "mean_r2": round(statistics.fmean(r for _, _, r in rows if r is not None), 3),
    }


# ---------- Rule check ----------


def rule_check(data: Dataset) -> dict:
    rng = random.Random(SEED)
    fits = estimate_all(data.weeks, data.categories)
    products = [k for k in fits if data.prices.get(k) and data.costs.get(k) and data.costs[k] > 0]
    max_prices = {
        k: round(data.prices[k] * rng.uniform(0.85, 1.15), 2)
        for k in products
        if rng.random() < 1 / 3
    }
    rule_sets = [
        Rules(m, c, r)
        for m in (0.0, 10.0, 25.0)
        for c in (5.0, 10.0, 20.0)
        for r in ("none", "end_9", "nearest_5", "nearest_10")
    ]
    checked = made = broken = conflicts = 0
    for rate in (GST_RATE, 0.0):
        for rules in rule_sets:
            for key in products:
                item = ProductInput(
                    key,
                    data.names.get(key, key),
                    data.prices[key],
                    data.costs[key],
                    1.0,
                    max_prices.get(key),
                )
                outcome = suggest(item, fits[key].value, fits[key].source, rules, rate)
                checked += 1
                if outcome.suggestion is None:
                    conflicts += outcome.skipped in CONFLICTS
                    continue
                made += 1
                s = outcome.suggestion
                if rule_violations(
                    s.current_price, s.suggested_price, s.cost, rules, rate, item.max_price
                ):
                    broken += 1
    return {
        "products": len(products),
        "rule_sets": len(rule_sets) * 2,
        "checked": checked,
        "suggestions": made,
        "violations": broken,
        "rule_conflicts_skipped": conflicts,
        "own_estimates": sum(1 for k in products if fits[k].source == "own"),
    }


# ---------- Saving ----------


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


def _fmt(value, digits: int = 2, suffix: str = "") -> str:
    if value is None:
        return "-"
    if isinstance(value, float):
        return f"{value:.{digits}f}{suffix}"
    return f"{value}{suffix}"


def write_results(info: dict, saved: bool) -> None:
    main, alt, truth, rules = info["main"], info["alt"], info["truth"], info["rules"]
    lines = [
        "# Pricing – evaluation results",
        "",
        "Purpose: how well the log-log price sensitivity predicts real sales changes, and proof "
        "that no suggestion breaks an owner rule.",
        "",
        f"Date: {info['date']}. Saved in `model_runs`: {'yes' if saved else 'no (no database)'}.",
        "",
        "## Setup",
        "",
        "| Item | Value |",
        "|------|-------|",
        f"| Dataset | {info['dataset']} |",
        f"| Products with weekly sales | {info['products']:,} |",
        f"| Weeks of data | {info['weeks']} (up to {info['end']}) |",
        f"| Products with a usable latest price change (test cases) | {info['cases']:,} |",
        "| Model | log(units) = a + b·log(price) (+ month dummies with 56+ weeks of history) "
        "(+ promo flag); OLS (statsmodels) |",
        "| Own estimate needs | 8+ weeks with sales and 4+ price levels before the change |",
        f"| Costs | {info['cost_note']} |",
        "",
        "## Hold-out test: the latest price change of each product",
        "",
        "The model is fitted only on the weeks before the change, then predicts the change in "
        "weekly units sold (up to 4 steady weeks before vs. after).",
        "",
        "| Model | Cases | R² (fit, mean) | R² (fit, median) | MAE (pp) | Median error (pp) "
        "| Direction right | No-change baseline MAE (pp) |",
        "|-------|-------|----------------|------------------|----------|-------------------"
        "|-----------------|-----------------------------|",
    ]
    for label, m in [
        ("App model, own estimates", main["own"]),
        ("App model, category average (fallback)", main["category"]),
        ("App model, all cases", main["all"]),
        ("Month dummies always on, all cases", alt["all"]),
    ]:
        if not m.get("cases"):
            lines.append(f"| {label} | 0 | - | - | - | - | - | - |")
            continue
        lines.append(
            f"| {label} | {m['cases']} | {_fmt(m['mean_r2'], 3)} | {_fmt(m['median_r2'], 3)} "
            f"| {_fmt(m['mae_pp'])} | {_fmt(m['median_ae_pp'])} "
            f"| {_fmt(m['direction_accuracy'] * 100 if m['direction_accuracy'] is not None else None, 0, '%')} "
            f"({m['direction_cases']}) | {_fmt(m['baseline_no_change_mae_pp'])} |"
        )
    lines += [
        "",
        "- pp = percentage points. Example: predicted -8% and real -11% is an error of 3 pp.",
        "- Direction right: share of cases (with a real change of 1% or more; count in brackets) "
        "where the model said 'more' or 'fewer' units correctly.",
        "- R² is from the fit on the training weeks (category averages have no R²).",
        "",
    ]
    if truth:
        lines += [
            "## Demo data: fitted vs. true elasticity",
            "",
            "The demo generator sets a true elasticity for the products with planned price changes "
            "(summary.json). Fitted on all weeks:",
            "",
            "| Model | Products | Fitted | Mean abs. error of b | Median abs. error of b "
            "| Elastic vs. inelastic right | Mean R² |",
            "|-------|----------|--------|----------------------|------------------------"
            "|-----------------------------|---------|",
        ]
        for label, t in [
            ("App model", truth["app"]),
            ("Month dummies always on", truth["always_months"]),
        ]:
            lines.append(
                f"| {label} | {t['products']} | {t['fitted']} | {_fmt(t.get('mae_b'), 3)} "
                f"| {_fmt(t.get('median_ae_b'), 3)} "
                f"| {_fmt((t.get('elastic_vs_inelastic_right') or 0) * 100, 0, '%')} "
                f"| {_fmt(t.get('mean_r2'), 3)} |"
            )
        lines.append("")
    lines += [
        "## Rule check: no suggestion breaks an owner rule",
        "",
        "| Products | Rule sets | Product × rule set checks | Suggestions made "
        "| Rule conflicts (no suggestion) | Violations |",
        "|----------|-----------|---------------------------|------------------"
        "|--------------------------------|------------|",
        f"| {rules['products']} | {rules['rule_sets']} | {rules['checked']:,} "
        f"| {rules['suggestions']:,} | {rules['rule_conflicts_skipped']:,} "
        f"| **{rules['violations']}** |",
        "",
        "Rule sets: min margin 0/10/25%, max change 5/10/20%, rounding none / ends in 9 / "
        "nearest 5 / nearest 10, prices with 18% tax included and without tax; a random max "
        "price (85–115% of the current price) for about a third of the products.",
        "",
    ]
    if info.get("notes"):
        lines += ["## Notes", ""] + [f"- {n}" for n in info["notes"]] + [""]
    lines += [
        "## Rerun",
        "",
        "```powershell",
        "python tools/make_demo_data.py          # only if you use the demo data",
        "python ml/eval/pricing_eval.py",
        "```",
        "",
        "To use dunnhumby The Complete Journey instead, see `ml/README.md`.",
        "",
    ]
    RESULTS.write_text("\n".join(lines), encoding="utf-8", newline="\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate the Pricing app.")
    parser.add_argument("--max-products", type=int, default=3000)
    parser.add_argument("--no-db", action="store_true")
    args = parser.parse_args()

    data = load_dataset(args.max_products)
    weeks = len({p.week_start for rows in data.weeks.values() for p in rows})
    print(f"{data.name}: {len(data.weeks):,} products, {weeks} weeks up to {data.end}")

    app_model = holdout(data, months="auto")
    forced_months = holdout(data, months="always")

    def split(result):
        rows = result["rows"]
        return {
            "own": _metrics([r for r in rows if r["source"] == "own"]),
            "category": _metrics([r for r in rows if r["source"] == "category"]),
            "all": _metrics(rows),
        }

    main_m, alt_m = split(app_model), split(forced_months)
    truth = {
        "app": true_elasticity_check(data, months="auto"),
        "always_months": true_elasticity_check(data, months="always"),
    }
    if truth["app"] is None:
        truth = None
    rules = rule_check(data)
    for label, m in [
        ("own", main_m["own"]),
        ("category", main_m["category"]),
        ("all", main_m["all"]),
        ("all, months forced", alt_m["all"]),
    ]:
        print(f"Hold-out {label:15} {m}")
    print(f"True elasticity check: {truth}")
    print(f"Rule check: {rules}")

    notes = []
    if data.true_elasticity == {} and "demo" in data.name:
        notes.append(
            "summary.json lists no price-change products: the demo data has few price changes. "
            "Run python tools/make_demo_data.py again with the newer generator, then rerun."
        )
    if "demo" in data.name:
        notes.append(
            "The demo data are generated with the same kind of demand curve the model assumes "
            "(units follow price ^ b), so these numbers are better than real store data will "
            "give. dunnhumby The Complete Journey was not in ml/data/dunnhumby/, so it was not "
            "run; see ml/README.md."
        )
    if main_m["all"].get("cases", 0) < 20:
        notes.append("Fewer than 20 test cases: treat the error numbers as rough.")

    info = {
        "date": datetime.now(UTC).strftime("%Y-%m-%d"),
        "dataset": data.name,
        "products": len(data.weeks),
        "weeks": weeks,
        "end": data.end.isoformat() if data.end else "-",
        "cases": app_model["cases"],
        "cost_note": data.cost_note,
        "main": main_m,
        "alt": alt_m,
        "truth": truth,
        "rules": rules,
        "notes": notes,
    }
    params = {"change_threshold": CHANGE, "window_weeks": WINDOW, "products": len(data.weeks)}
    rows = [
        {
            "app": "pricing",
            "model": "loglog_ols_app",
            "dataset": data.name[:100],
            "params": params,
            "metrics": {**main_m, "true_elasticity": truth},
        },
        {
            "app": "pricing",
            "model": "loglog_ols_months_forced",
            "dataset": data.name[:100],
            "params": params,
            "metrics": alt_m,
        },
        {
            "app": "pricing",
            "model": "rule_check",
            "dataset": data.name[:100],
            "params": {"rule_sets": rules["rule_sets"]},
            "metrics": rules,
        },
    ]
    saved = False if args.no_db else save_model_runs(rows)
    write_results(info, saved)
    print(f"Written to {RESULTS.relative_to(ROOT)}")
    return 1 if rules["violations"] else 0


if __name__ == "__main__":
    sys.exit(main())
