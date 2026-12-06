"""Run the Assortment analysis for a store and save the results (with storage caps).

One run at a time per store. Only the last 3 runs per store and branch are kept, each with
at most 5,000 rules and 1,000 item sets (ADR 0015).
"""

import logging
import uuid
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import delete, insert, select
from sqlalchemy.orm import Session

from assortment_app.backend.baskets import DEFAULT_PERIOD, load_baskets, resolve_period
from assortment_app.backend.mining import mine
from assortment_app.backend.models import AssocItemset, AssocRule, AssocRun
from assortment_app.backend.rules import (
    MAX_ITEMSETS,
    MAX_RULES,
    MIN_BILLS,
    MODES,
    Thresholds,
    make_bundles,
    make_rules,
)
from core.backend.app_state import mark_fresh
from core.backend.database import SessionLocal
from core.backend.models import Store

log = logging.getLogger("retailyst.assortment")

KEEP_RUNS = 3
STUCK_AFTER = timedelta(minutes=30)  # a "running" run older than this is treated as failed


class RunBusy(Exception):
    """Another run for this store has not finished yet."""


def active_run(db: Session, store_id: uuid.UUID) -> AssocRun | None:
    cutoff = datetime.now(UTC) - STUCK_AFTER
    return db.scalar(
        select(AssocRun).where(
            AssocRun.store_id == store_id,
            AssocRun.status.in_(("queued", "running")),
            AssocRun.started_at >= cutoff,
        )
    )


def create_run(
    db: Session,
    store: Store,
    branch_id: uuid.UUID | None = None,
    period: str = DEFAULT_PERIOD,
    start: date | None = None,
    end: date | None = None,
    mode: str = "all",
    thresholds: Thresholds | None = None,
    trigger: str = "manual",
) -> AssocRun:
    """Save a queued run. Raises RunBusy if one is already queued or running."""
    if active_run(db, store.id):
        raise RunBusy("An analysis is already running for this store. Please wait.")
    chosen = thresholds if mode == "expert" and thresholds else MODES.get(mode, MODES["all"])
    window = resolve_period(db, store, period, start, end)
    today = datetime.now(UTC).date()
    run = AssocRun(
        store_id=store.id,
        branch_id=branch_id,
        period_start=window.start if window else today,
        period_end=window.end if window else today,
        mode=mode,
        min_support=chosen.min_support,
        min_confidence=chosen.min_confidence,
        min_lift=chosen.min_lift,
        bills_used=0,
        items_used=0,
        rules_found=0,
        trigger=trigger,
        status="queued",
    )
    db.add(run)
    db.flush()
    return run


def _save(db: Session, run: AssocRun, rules, bundles) -> None:
    rule_rows = [
        {
            "run_id": run.id,
            "store_id": run.store_id,
            "antecedent": list(r.antecedent),
            "consequent": list(r.consequent),
            "support": r.support,
            "confidence": r.confidence,
            "lift": r.lift,
            "bills_count": r.bills_count,
        }
        for r in rules[:MAX_RULES]
    ]
    itemset_rows = [
        {
            "run_id": run.id,
            "store_id": run.store_id,
            "product_ids": list(b.products),
            "support": b.support,
            "lift": b.lift,
            "size": len(b.products),
            "bills_count": b.bills_count,
        }
        for b in bundles[:MAX_ITEMSETS]
    ]
    for start in range(0, len(rule_rows), 1000):
        db.execute(insert(AssocRule), rule_rows[start : start + 1000])
    if itemset_rows:
        db.execute(insert(AssocItemset), itemset_rows)


def _prune_old_runs(db: Session, run: AssocRun) -> None:
    """Keep only the newest KEEP_RUNS finished runs for this store and branch."""
    db.flush()  # sessions do not autoflush: write this run's new status first
    same_scope = (
        AssocRun.branch_id.is_(None)
        if run.branch_id is None
        else AssocRun.branch_id == run.branch_id
    )
    old = db.scalars(
        select(AssocRun.id)
        .where(AssocRun.store_id == run.store_id, same_scope)
        .where(AssocRun.status.in_(("done", "not_enough_data", "failed")))
        .order_by(AssocRun.started_at.desc())
        .offset(KEEP_RUNS)
    ).all()
    if old:
        db.execute(delete(AssocRun).where(AssocRun.id.in_(old)))


def execute_run(db: Session, run: AssocRun) -> AssocRun:
    """Mine the baskets and save the results. The caller commits."""
    store = db.get(Store, run.store_id)
    run.status = "running"
    run.started_at = datetime.now(UTC)
    started_at = run.started_at
    db.flush()

    window = resolve_period(db, store, "custom", run.period_start, run.period_end)
    baskets = load_baskets(db, store, window, run.branch_id)
    run.bills_used = len(baskets)
    if len(baskets) < MIN_BILLS:
        run.status = "not_enough_data"
        run.finished_at = datetime.now(UTC)
        _prune_old_runs(db, run)
        return run

    thresholds = Thresholds(run.min_support, run.min_confidence, run.min_lift)
    result = mine(baskets, thresholds.min_support)
    rules = make_rules(result.itemsets, result.n_bills, thresholds)
    bundles = make_bundles(result.itemsets, result.n_bills, thresholds.min_lift)
    _save(db, run, rules, bundles)

    run.items_used = result.n_items
    run.rules_found = len(rules)
    run.seconds = round(result.seconds, 3)
    run.status = "done"
    run.finished_at = datetime.now(UTC)
    _prune_old_runs(db, run)
    if run.branch_id is None:
        mark_fresh(db, store.id, "assortment", started_at)
    return run


def run_in_background(run_id: uuid.UUID) -> None:
    """Background task: run one queued analysis in its own session."""
    with SessionLocal() as db:
        run = db.get(AssocRun, run_id)
        if run is None or run.status != "queued":
            return
        try:
            execute_run(db, run)
            db.commit()
        except Exception as exc:
            db.rollback()
            log.exception("Assortment run %s failed", run_id)
            run = db.get(AssocRun, run_id)
            run.status = "failed"
            run.error = f"{type(exc).__name__}: {exc}"[:2000]
            run.finished_at = datetime.now(UTC)
            db.commit()


def latest_run(
    db: Session, store_id: uuid.UUID, branch_id: uuid.UUID | None = None, done_only: bool = True
) -> AssocRun | None:
    scope = AssocRun.branch_id.is_(None) if branch_id is None else AssocRun.branch_id == branch_id
    query = select(AssocRun).where(AssocRun.store_id == store_id, scope)
    if done_only:
        query = query.where(AssocRun.status == "done")
    return db.scalar(query.order_by(AssocRun.started_at.desc()).limit(1))
