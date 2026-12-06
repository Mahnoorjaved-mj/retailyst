"""Run the Pricing analysis for a store and save the results.

A run: refresh cost change alerts, measure price sensitivity per product (52 weeks back from the
last day with sales), and make price suggestions that follow the owner's rules.

One run at a time per store. Only the last 3 finished runs are kept. When old runs are deleted,
their elasticity rows go with them; their 'new' and 'rejected' suggestions are deleted first,
and 'accepted' and 'exported' suggestions stay (run_id becomes NULL).
A new run replaces the 'new' suggestions of earlier runs.
"""

import logging
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, insert, select
from sqlalchemy.orm import Session

from core.backend.app_state import mark_fresh
from core.backend.database import SessionLocal
from core.backend.datahub.models import Product
from core.backend.models import Store
from pricing_app.backend.costs import refresh_cost_alerts
from pricing_app.backend.elasticity import LOOKBACK_WEEKS, MIN_WEEKS, estimate_all
from pricing_app.backend.margins import tax_rate
from pricing_app.backend.models import Elasticity, PriceSuggestion, PricingRun
from pricing_app.backend.rules import CONFLICTS, as_decimal, load_max_prices, load_rules
from pricing_app.backend.sales import current_prices, data_end, recent_weekly_qty, weekly_points
from pricing_app.backend.suggest import ProductInput, suggest

log = logging.getLogger("retailyst.pricing")

KEEP_RUNS = 3
STUCK_AFTER = timedelta(minutes=30)  # a "running" run older than this is treated as failed


class RunBusy(Exception):
    """Another run for this store has not finished yet."""


def active_run(db: Session, store_id: uuid.UUID) -> PricingRun | None:
    cutoff = datetime.now(UTC) - STUCK_AFTER
    return db.scalar(
        select(PricingRun).where(
            PricingRun.store_id == store_id,
            PricingRun.status.in_(("queued", "running")),
            PricingRun.started_at >= cutoff,
        )
    )


def latest_run(db: Session, store_id: uuid.UUID, done_only: bool = True) -> PricingRun | None:
    query = select(PricingRun).where(PricingRun.store_id == store_id)
    if done_only:
        query = query.where(PricingRun.status == "done")
    return db.scalar(query.order_by(PricingRun.started_at.desc()).limit(1))


def create_run(db: Session, store: Store, trigger: str = "manual") -> PricingRun:
    """Save a queued run. Raises RunBusy if one is already queued or running."""
    if active_run(db, store.id):
        raise RunBusy("A pricing run is already going for this store. Please wait.")
    run = PricingRun(
        store_id=store.id,
        status="queued",
        trigger=trigger,
        products_used=0,
        suggestions_made=0,
        rule_conflicts=0,
    )
    db.add(run)
    db.flush()
    return run


def _prune_old_runs(db: Session, run: PricingRun) -> None:
    """Keep only the newest KEEP_RUNS finished runs of the store."""
    db.flush()
    old = list(
        db.scalars(
            select(PricingRun.id)
            .where(PricingRun.store_id == run.store_id)
            .where(PricingRun.status.in_(("done", "not_enough_data", "failed")))
            .order_by(PricingRun.started_at.desc())
            .offset(KEEP_RUNS)
        )
    )
    if old:
        db.execute(
            delete(PriceSuggestion).where(
                PriceSuggestion.run_id.in_(old), PriceSuggestion.status.in_(("new", "rejected"))
            )
        )
        db.execute(delete(PricingRun).where(PricingRun.id.in_(old)))


def _finish(db: Session, run: PricingRun, status: str, note: str | None = None) -> PricingRun:
    run.status = status
    run.error = note
    run.finished_at = datetime.now(UTC)
    _prune_old_runs(db, run)
    return run


def execute_run(db: Session, run: PricingRun) -> PricingRun:
    """Measure elasticities and make suggestions. The caller commits."""
    store = db.get(Store, run.store_id)
    run.status = "running"
    run.started_at = datetime.now(UTC)
    started_at = run.started_at
    db.flush()

    refresh_cost_alerts(db, store)
    end = data_end(db, store)
    if end is None:
        return _finish(db, run, "not_enough_data", "No sales yet. Upload sales first.")

    points = weekly_points(db, store, end, LOOKBACK_WEEKS)
    weeks_with_sales = len({p.week_start for rows in points.values() for p in rows})
    if weeks_with_sales < MIN_WEEKS:
        return _finish(
            db,
            run,
            "not_enough_data",
            f"Need at least {MIN_WEEKS} weeks of sales; found {weeks_with_sales}.",
        )

    products = {
        str(pid): (name, category, float(cost) if cost is not None else None)
        for pid, name, category, cost in db.execute(
            select(Product.id, Product.name, Product.category, Product.cost_price).where(
                Product.store_id == store.id, Product.merged_into_id.is_(None)
            )
        )
    }
    points = {pid: rows for pid, rows in points.items() if pid in products}
    categories = {pid: products[pid][1] for pid in points}
    fits = estimate_all(points, categories)
    run.products_used = len(fits)
    if not any(f.source == "own" for f in fits.values()):
        return _finish(
            db,
            run,
            "not_enough_data",
            "No product has had enough different prices yet to measure how sales react to price.",
        )

    db.execute(
        insert(Elasticity),
        [
            {
                "run_id": run.id,
                "store_id": store.id,
                "product_id": uuid.UUID(pid),
                "value": round(fit.value, 4),
                "r2": round(fit.r2, 4) if fit.r2 is not None else None,
                "points": fit.points,
                "source": fit.source,
            }
            for pid, fit in fits.items()
        ],
    )

    # A new run replaces the suggestions nobody decided on yet.
    db.execute(
        delete(PriceSuggestion).where(
            PriceSuggestion.store_id == store.id, PriceSuggestion.status == "new"
        )
    )
    waiting_export = set(
        str(pid)
        for pid in db.scalars(
            select(PriceSuggestion.product_id).where(
                PriceSuggestion.store_id == store.id, PriceSuggestion.status == "accepted"
            )
        )
    )
    rules = load_rules(db, store.id)
    max_prices = load_max_prices(db, store.id)
    prices = current_prices(db, store, end)
    rate = tax_rate(store.tax_mode)

    rows, conflicts = [], 0
    for pid, fit in fits.items():
        name, _, cost = products[pid]
        price = prices.get(pid)
        if pid in waiting_export or not price or not cost or cost <= 0:
            continue
        item = ProductInput(
            pid, name, price, cost, recent_weekly_qty(points[pid], end), max_prices.get(pid)
        )
        outcome = suggest(item, fit.value, fit.source, rules, rate, store.currency)
        if outcome.skipped in CONFLICTS:
            conflicts += 1
        s = outcome.suggestion
        if s is None:
            continue
        rows.append(
            {
                "run_id": run.id,
                "store_id": store.id,
                "product_id": uuid.UUID(pid),
                "current_price": as_decimal(s.current_price),
                "cost": as_decimal(s.cost),
                "suggested_price": as_decimal(s.suggested_price),
                "elasticity": round(s.elasticity, 4),
                "elasticity_source": s.source,
                "reason": s.reason,
                "expected_qty_change_pct": s.expected_qty_change_pct,
                "expected_profit_change": s.expected_profit_change,
                "status": "new",
            }
        )
    if rows:
        db.execute(insert(PriceSuggestion), rows)
    run.suggestions_made = len(rows)
    run.rule_conflicts = conflicts
    _finish(db, run, "done")
    mark_fresh(db, store.id, "pricing", started_at)
    return run


def run_in_background(run_id: uuid.UUID) -> None:
    """Background task: run one queued analysis in its own session."""
    with SessionLocal() as db:
        run = db.get(PricingRun, run_id)
        if run is None or run.status != "queued":
            return
        try:
            execute_run(db, run)
            db.commit()
        except Exception as exc:
            db.rollback()
            log.exception("Pricing run %s failed", run_id)
            run = db.get(PricingRun, run_id)
            run.status = "failed"
            run.error = f"{type(exc).__name__}: {exc}"[:2000]
            run.finished_at = datetime.now(UTC)
            db.commit()
