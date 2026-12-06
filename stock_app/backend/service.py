"""Run the Stock forecast for a store and save the results (with storage caps).

One run at a time per store. A run: build daily series, backtest and pick a model per
product and branch, forecast 30 days, work out the reorder list and the alerts, save.
Only the latest finished run's forecasts and reorder items are kept, plus the last 3 runs
(ADR 0016).
"""

import logging
import time
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, insert, select
from sqlalchemy.orm import Session

from core.backend.app_state import mark_fresh
from core.backend.database import SessionLocal
from core.backend.datahub.models import Product
from core.backend.models import Store
from stock_app.backend import alerts as rules
from stock_app.backend.models import (
    Forecast,
    ForecastRun,
    OrderSetting,
    ReorderItem,
    StockAlert,
)
from stock_app.backend.reorder import SettingRow, SettingsResolver, compute_reorder
from stock_app.backend.select import HORIZON_DAYS, NotEnoughData, run_forecast
from stock_app.backend.series import load_series

log = logging.getLogger("retailyst.stock")

KEEP_RUNS = 3
STUCK_AFTER = timedelta(minutes=60)  # a "running" run older than this is treated as failed
KEEP_RESOLVED_ALERTS = timedelta(days=30)
BATCH = 5000


class RunBusy(Exception):
    """Another run for this store has not finished yet."""


def active_run(db: Session, store_id: uuid.UUID) -> ForecastRun | None:
    cutoff = datetime.now(UTC) - STUCK_AFTER
    return db.scalar(
        select(ForecastRun).where(
            ForecastRun.store_id == store_id,
            ForecastRun.status.in_(("queued", "running")),
            ForecastRun.started_at >= cutoff,
        )
    )


def latest_run(db: Session, store_id: uuid.UUID, done_only: bool = True) -> ForecastRun | None:
    query = select(ForecastRun).where(ForecastRun.store_id == store_id)
    if done_only:
        query = query.where(ForecastRun.status == "done")
    return db.scalar(query.order_by(ForecastRun.started_at.desc()).limit(1))


def create_run(db: Session, store: Store, trigger: str = "manual") -> ForecastRun:
    """Save a queued run. Raises RunBusy if one is already queued or running."""
    if active_run(db, store.id):
        raise RunBusy("A forecast is already running for this store. Please wait.")
    run = ForecastRun(
        store_id=store.id,
        model="auto",
        horizon_days=HORIZON_DAYS,
        status="queued",
        trigger=trigger,
        metrics={},
    )
    db.add(run)
    db.flush()
    return run


def setting_rows(db: Session, store_id: uuid.UUID) -> list[SettingRow]:
    return [
        SettingRow(
            level=row.level,
            delivery_days=row.delivery_days,
            safety_days=float(row.safety_days) if row.safety_days is not None else None,
            safety_qty=float(row.safety_qty) if row.safety_qty is not None else None,
            category=row.category,
            product_id=str(row.product_id) if row.product_id else None,
        )
        for row in db.scalars(select(OrderSetting).where(OrderSetting.store_id == store_id))
    ]


def _insert(db: Session, table, rows: list[dict]) -> None:
    for start in range(0, len(rows), BATCH):
        db.execute(insert(table), rows[start : start + BATCH])


def _prune_old_runs(db: Session, run: ForecastRun) -> None:
    """Keep the newest KEEP_RUNS finished runs, and always the run whose results are shown."""
    db.flush()
    keep = latest_run(db, run.store_id)
    old = db.scalars(
        select(ForecastRun.id)
        .where(ForecastRun.store_id == run.store_id)
        .where(ForecastRun.status.in_(("done", "not_enough_data", "failed")))
        .order_by(ForecastRun.started_at.desc())
        .offset(KEEP_RUNS)
    ).all()
    old = [run_id for run_id in old if keep is None or run_id != keep.id]
    if old:
        db.execute(delete(ForecastRun).where(ForecastRun.id.in_(old)))


def _save_alerts(db: Session, store_id: uuid.UUID, found: dict[tuple, dict]) -> None:
    """found: (kind, branch_id, product_id) -> details. Open alerts that no longer apply are
    resolved; the rest are updated or added. Resolved alerts older than 30 days are deleted."""
    now = datetime.now(UTC)
    open_alerts = db.scalars(
        select(StockAlert).where(StockAlert.store_id == store_id, StockAlert.resolved_at.is_(None))
    ).all()
    seen = set()
    for alert in open_alerts:
        key = (alert.kind, str(alert.branch_id), str(alert.product_id))
        if key in found and key not in seen:
            alert.details = found[key]
            seen.add(key)
        else:
            alert.resolved_at = now
    new_rows = [
        {
            "id": uuid.uuid4(),
            "store_id": store_id,
            "kind": kind,
            "branch_id": uuid.UUID(branch_id),
            "product_id": uuid.UUID(product_id),
            "details": details,
        }
        for (kind, branch_id, product_id), details in found.items()
        if (kind, branch_id, product_id) not in seen
    ]
    if new_rows:
        _insert(db, StockAlert, new_rows)
    db.execute(
        delete(StockAlert).where(
            StockAlert.store_id == store_id,
            StockAlert.resolved_at.is_not(None),
            StockAlert.resolved_at < now - KEEP_RESOLVED_ALERTS,
        )
    )


def execute_run(db: Session, run: ForecastRun) -> ForecastRun:
    """Forecast, build the reorder list and alerts, and save. The caller commits."""
    store = db.get(Store, run.store_id)
    run.status = "running"
    run.started_at = datetime.now(UTC)
    started_at = run.started_at
    clock = time.perf_counter()
    db.flush()

    series = load_series(db, store)
    try:
        result = run_forecast(series, run.horizon_days)
    except NotEnoughData as exc:
        run.status = "not_enough_data"
        run.error = str(exc)
        run.metrics = {"series": len(series), "days": int(series.qty.shape[1])}
        run.finished_at = datetime.now(UTC)
        _prune_old_runs(db, run)
        return run

    first_day = series.end + timedelta(days=1)
    forecast_rows = []
    by_key: dict[tuple[str, str], list[float]] = {}
    for i, (branch_id, product_id) in enumerate(series.keys):
        by_key[(branch_id, product_id)] = [float(v) for v in result.value[i]]
        for h in range(run.horizon_days):
            forecast_rows.append(
                {
                    "run_id": run.id,
                    "store_id": store.id,
                    "branch_id": uuid.UUID(branch_id),
                    "product_id": uuid.UUID(product_id),
                    "date": first_day + timedelta(days=h),
                    "value": round(float(result.value[i, h]), 3),
                    "low": round(float(result.low[i, h]), 3),
                    "high": round(float(result.high[i, h]), 3),
                    "model": result.model[i],
                    "wape": round(result.wape[i], 4) if result.wape[i] is not None else None,
                    "confidence": result.confidence[i],
                }
            )

    products = {
        str(pid): (category, float(cost) if cost is not None else None)
        for pid, category, cost in db.execute(
            select(Product.id, Product.category, Product.cost_price).where(
                Product.store_id == store.id
            )
        )
    }
    resolver = SettingsResolver(setting_rows(db, store.id))
    stock = rules.stock_on_hand(db, store)
    last_sales = rules.last_sale_days(db, store)
    reorder_rows, found_alerts = [], {}
    for (branch_id, product_id), on_hand in stock.items():
        if product_id not in products:
            continue
        category, cost = products[product_id]
        setting = resolver.get(product_id, category)
        item = compute_reorder(
            by_key.get((branch_id, product_id), [0.0] * run.horizon_days), on_hand, setting
        )
        reorder_rows.append(
            {
                "run_id": run.id,
                "store_id": store.id,
                "branch_id": uuid.UUID(branch_id),
                "product_id": uuid.UUID(product_id),
                **item.__dict__,
            }
        )
        if rules.is_stock_out_soon(item.days_of_cover, item.delivery_days):
            found_alerts[("stock_out_soon", branch_id, product_id)] = {
                "stock": item.stock_on_hand,
                "days_of_cover": item.days_of_cover,
                "delivery_days": item.delivery_days,
                "daily_forecast": item.daily_forecast,
                "reorder_qty": item.reorder_qty,
                "reason": item.reason,
            }
        last = last_sales.get((branch_id, product_id))
        if rules.is_dead_stock(on_hand, last, series.end):
            found_alerts[("dead_stock", branch_id, product_id)] = {
                "stock": on_hand,
                "last_sale": last.isoformat() if last else None,
                "days_without_sales": (series.end - last).days if last else None,
                "cost_price": cost,
                "money_stuck": rules.money_stuck(on_hand, cost),
            }

    _insert(db, Forecast, forecast_rows)
    _insert(db, ReorderItem, reorder_rows)
    # Keep only this run's rows (storage cap).
    db.execute(delete(Forecast).where(Forecast.store_id == store.id, Forecast.run_id != run.id))
    db.execute(
        delete(ReorderItem).where(ReorderItem.store_id == store.id, ReorderItem.run_id != run.id)
    )
    _save_alerts(db, store.id, found_alerts)

    run.metrics = {
        **result.metrics,
        "data_up_to": series.end.isoformat(),
        "forecast_from": first_day.isoformat(),
        "stock_items": len(reorder_rows),
        "to_reorder": sum(1 for r in reorder_rows if r["reorder_qty"] > 0),
        "stock_out_soon": sum(1 for k in found_alerts if k[0] == "stock_out_soon"),
        "dead_stock": sum(1 for k in found_alerts if k[0] == "dead_stock"),
        "total_seconds": round(time.perf_counter() - clock, 2),
    }
    run.status = "done"
    run.finished_at = datetime.now(UTC)
    _prune_old_runs(db, run)
    mark_fresh(db, store.id, "stock", started_at)
    return run


def fail_run(db: Session, run_id: uuid.UUID, exc: Exception) -> None:
    run = db.get(ForecastRun, run_id)
    if run is None:
        return
    run.status = "failed"
    run.error = f"{type(exc).__name__}: {exc}"[:2000]
    run.finished_at = datetime.now(UTC)
    db.commit()


def run_in_background(run_id: uuid.UUID) -> None:
    """Background task: run one queued forecast in its own session."""
    with SessionLocal() as db:
        run = db.get(ForecastRun, run_id)
        if run is None or run.status != "queued":
            return
        try:
            execute_run(db, run)
            db.commit()
        except Exception as exc:
            db.rollback()
            log.exception("Stock run %s failed", run_id)
            fail_run(db, run_id, exc)
