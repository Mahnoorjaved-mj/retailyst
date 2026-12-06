"""Read saved results: rules, recommendations, bundles, shelf ideas, branch and month views."""

import uuid
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from assortment_app.backend.models import AssocItemset, AssocRule, AssocRun
from assortment_app.backend.rules import MODES
from core.backend.datahub.models import Bill, BillLine, Product
from core.backend.models import Branch, Store

SORTS = {
    "lift": (AssocRule.lift.desc(), AssocRule.confidence.desc()),
    "confidence": (AssocRule.confidence.desc(), AssocRule.lift.desc()),
    "support": (AssocRule.support.desc(), AssocRule.lift.desc()),
}


def products(db: Session, store_id: uuid.UUID, ids) -> dict[str, dict]:
    """Product details for display, by ID (as text)."""
    wanted = {uuid.UUID(i) for i in ids}
    if not wanted:
        return {}
    rows = db.execute(
        select(Product.id, Product.name, Product.sku, Product.category).where(
            Product.store_id == store_id, Product.id.in_(wanted)
        )
    )
    return {
        str(pid): {"id": str(pid), "name": name, "sku": sku, "category": category}
        for pid, name, sku, category in rows
    }


def pct(value: float) -> str:
    return f"{value * 100:.0f}%"


def names(items: list[dict]) -> str:
    return " + ".join(i["name"] for i in items)


# ---------- Rules ----------


@dataclass
class RuleFilter:
    mode: str | None = None
    product_id: str | None = None
    category: str | None = None
    min_lift: float | None = None
    sort: str = "lift"
    page: int = 1
    page_size: int = 50


def rules_query(run: AssocRun, f: RuleFilter, db: Session):
    query = select(AssocRule).where(AssocRule.run_id == run.id)
    if f.mode in MODES:
        t = MODES[f.mode]
        query = query.where(
            AssocRule.support >= t.min_support,
            AssocRule.confidence >= t.min_confidence,
            AssocRule.lift >= t.min_lift,
        )
    if f.min_lift is not None:
        query = query.where(AssocRule.lift >= f.min_lift)
    if f.product_id:
        query = query.where(
            or_(
                AssocRule.antecedent.any(f.product_id),
                AssocRule.consequent.any(f.product_id),
            )
        )
    if f.category:
        ids = [
            str(pid)
            for pid in db.scalars(
                select(Product.id).where(
                    Product.store_id == run.store_id,
                    func.lower(Product.category) == f.category.lower(),
                )
            )
        ]
        query = query.where(
            or_(AssocRule.antecedent.overlap(ids), AssocRule.consequent.overlap(ids))
        )
    return query


def list_rules(db: Session, run: AssocRun, f: RuleFilter) -> tuple[int, list[dict]]:
    query = rules_query(run, f, db)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.scalars(
        query.order_by(*SORTS.get(f.sort, SORTS["lift"]))
        .offset((f.page - 1) * f.page_size)
        .limit(f.page_size)
    ).all()
    return total, describe_rules(db, run.store_id, rows)


def describe_rules(db: Session, store_id: uuid.UUID, rows) -> list[dict]:
    info = products(db, store_id, {i for r in rows for i in [*r.antecedent, *r.consequent]})
    result = []
    for r in rows:
        ante = [info[i] for i in r.antecedent if i in info]
        cons = [info[i] for i in r.consequent if i in info]
        result.append(
            {
                "id": r.id,
                "antecedent": ante,
                "consequent": cons,
                "support": r.support,
                "confidence": r.confidence,
                "lift": r.lift,
                "bills_count": r.bills_count,
                "text": f"{pct(r.confidence)} of bills with {names(ante)} also have {names(cons)}.",
            }
        )
    return result


# ---------- Recommendations, bundles, shelf ----------


def recommendations(db: Session, run: AssocRun, product_id: str, limit: int = 5) -> list[dict]:
    """What customers usually buy with this product (rules where it is the only antecedent)."""
    rows = db.scalars(
        select(AssocRule)
        .where(AssocRule.run_id == run.id, AssocRule.antecedent == [product_id])
        .where(func.cardinality(AssocRule.consequent) == 1)
        .order_by(AssocRule.lift.desc(), AssocRule.confidence.desc())
        .limit(limit)
    ).all()
    return describe_rules(db, run.store_id, rows)


def bundles(db: Session, run: AssocRun, limit: int = 20) -> list[dict]:
    rows = db.scalars(
        select(AssocItemset)
        .where(AssocItemset.run_id == run.id, AssocItemset.lift > 1)
        .order_by(AssocItemset.lift.desc(), AssocItemset.support.desc())
        .limit(limit)
    ).all()
    info = products(db, run.store_id, {i for b in rows for i in b.product_ids})
    result = []
    for b in rows:
        items = [info[i] for i in b.product_ids if i in info]
        result.append(
            {
                "id": b.id,
                "products": items,
                "support": b.support,
                "lift": b.lift,
                "bills_count": b.bills_count,
                "text": (
                    f"Bought together in {b.bills_count:,} bills ({pct(b.support)} of all bills), "
                    f"{b.lift:.1f} times more often than by chance."
                ),
            }
        )
    return result


def shelf_suggestions(db: Session, run: AssocRun, limit: int = 20) -> list[dict]:
    """Strong pairs whose products are in different categories: place them near each other."""
    rows = db.scalars(
        select(AssocRule)
        .where(AssocRule.run_id == run.id, AssocRule.lift >= MODES["medium"].min_lift)
        .where(
            func.cardinality(AssocRule.antecedent) == 1,
            func.cardinality(AssocRule.consequent) == 1,
        )
        .order_by(AssocRule.lift.desc(), AssocRule.confidence.desc())
        .limit(limit * 10)
    ).all()
    info = products(db, run.store_id, {i for r in rows for i in [*r.antecedent, *r.consequent]})
    seen, result = set(), []
    for r in rows:
        a, b = info.get(r.antecedent[0]), info.get(r.consequent[0])
        if not a or not b or not a["category"] or not b["category"]:
            continue
        if a["category"].lower() == b["category"].lower():
            continue
        pair = frozenset((a["id"], b["id"]))
        if pair in seen:
            continue
        seen.add(pair)
        result.append(
            {
                "product": a,
                "place_near": b,
                "confidence": r.confidence,
                "lift": r.lift,
                "bills_count": r.bills_count,
                "text": (
                    f"Place {b['name']} near {a['name']}: bought together in "
                    f"{pct(r.confidence)} of {a['name']} bills."
                ),
            }
        )
        if len(result) >= limit:
            break
    return result


# ---------- Branch comparison and seasonal view (computed from sales) ----------


def _pair_counts(db: Session, store: Store, run: AssocRun, a: str, b: str, group):
    zone = ZoneInfo(store.timezone)
    start = datetime.combine(run.period_start, time.min, zone)
    end = datetime.combine(run.period_end + timedelta(days=1), time.min, zone)
    a_id, b_id = uuid.UUID(a), uuid.UUID(b)
    per_bill = (
        select(
            group.label("grp"),
            func.bool_or(BillLine.product_id == a_id).label("has_a"),
            func.bool_or(BillLine.product_id == b_id).label("has_b"),
        )
        .join(Bill, Bill.id == BillLine.bill_id)
        .where(
            Bill.store_id == store.id,
            Bill.is_refund.is_(False),
            BillLine.qty > 0,
            Bill.sold_at >= start,
            Bill.sold_at < end,
        )
        .group_by(Bill.id, group)
        .subquery()
    )
    query = select(
        per_bill.c.grp,
        func.count(),
        func.count().filter(per_bill.c.has_a),
        func.count().filter(per_bill.c.has_b),
        func.count().filter(and_(per_bill.c.has_a, per_bill.c.has_b)),
    ).group_by(per_bill.c.grp)
    return db.execute(query.order_by(per_bill.c.grp)).all()


def _metrics(total: int, n_a: int, n_b: int, n_ab: int) -> dict:
    support = n_ab / total if total else 0.0
    confidence = n_ab / n_a if n_a else 0.0
    lift = confidence / (n_b / total) if total and n_b else 0.0
    return {
        "bills": total,
        "bills_together": n_ab,
        "support": support,
        "confidence": confidence,
        "lift": lift,
    }


def branch_comparison(
    db: Session, store: Store, run: AssocRun, a: str, b: str, branch_ids: set[uuid.UUID]
) -> dict:
    branches = {
        bid: (code, name)
        for bid, code, name in db.execute(
            select(Branch.id, Branch.code, Branch.name).where(Branch.store_id == store.id)
        )
    }
    rows = []
    for branch_id, total, n_a, n_b, n_ab in _pair_counts(db, store, run, a, b, Bill.branch_id):
        if branch_id not in branch_ids:
            continue
        code, name = branches[branch_id]
        rows.append(
            {"branch_id": str(branch_id), "code": code, "name": name}
            | _metrics(total, n_a, n_b, n_ab)
        )
    info = products(db, store.id, [a, b])
    rows.sort(key=lambda r: r["code"])  # stable order for screens (branch IDs are random)
    return {"product_a": info.get(a), "product_b": info.get(b), "branches": rows}


def top_pairs(db: Session, run: AssocRun, limit: int = 5) -> list[tuple[str, str]]:
    rows = db.execute(
        select(AssocRule.antecedent, AssocRule.consequent)
        .where(
            AssocRule.run_id == run.id,
            func.cardinality(AssocRule.antecedent) == 1,
            func.cardinality(AssocRule.consequent) == 1,
        )
        .order_by(AssocRule.lift.desc(), AssocRule.confidence.desc())
        .limit(limit * 4)
    )
    seen, pairs = set(), []
    for ante, cons in rows:
        key = frozenset((ante[0], cons[0]))
        if key not in seen:
            seen.add(key)
            pairs.append((ante[0], cons[0]))
        if len(pairs) >= limit:
            break
    return pairs


def seasonal(db: Session, store: Store, run: AssocRun, limit: int = 5) -> dict:
    """Support per month for the top pairs. Needs at least 2 months in the run's period."""
    month = func.date_trunc("month", func.timezone(store.timezone, Bill.sold_at))
    series = []
    months: set[str] = set()
    for a, b in top_pairs(db, run, limit):
        points = []
        for grp, total, n_a, n_b, n_ab in _pair_counts(db, store, run, a, b, month):
            label = grp.strftime("%Y-%m")
            months.add(label)
            points.append({"month": label} | _metrics(total, n_a, n_b, n_ab))
        info = products(db, store.id, [a, b])
        series.append({"product_a": info.get(a), "product_b": info.get(b), "points": points})
    return {"enough_months": len(months) >= 2, "months": sorted(months), "series": series}
