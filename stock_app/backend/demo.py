"""Demo step for tools/setup_demo.py: run one Stock forecast for the demo store."""

from sqlalchemy.orm import Session

from core.backend.models import Store
from stock_app.backend.service import create_run, execute_run


def run_demo_analysis(db: Session, store: Store) -> str:
    run = create_run(db, store, trigger="manual")
    db.commit()
    execute_run(db, run)
    db.commit()
    m = run.metrics or {}
    if run.status != "done":
        return f"run {run.status}"
    wape = m.get("wape")
    accuracy = f"WAPE {wape:.1%}" if wape is not None else "no backtest"
    return (
        f"run done, {m.get('series', 0):,} product-branch series, {accuracy}, "
        f"{m.get('to_reorder', 0)} items to reorder, {m.get('stock_out_soon', 0)} running out, "
        f"{m.get('dead_stock', 0)} dead stock"
    )
