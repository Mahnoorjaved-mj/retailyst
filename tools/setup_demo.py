"""Create (or reset) the demo store "Al-Noor Mart" and fill it with the demo data.

What it does, using the app's own code (no running server needed):
  1. Deletes the old "Al-Noor Mart" store if it exists (only that store and its data).
  2. Creates the store with branches Gulshan (BR01), DHA (BR02) and Saddar (BR03).
  3. Creates users: the Super Admin (from .env, if missing), a Store Admin and a branch
     manager who can only see Gulshan.
  4. Uploads ml/data/demo/products.csv, sales.csv and stock.csv through the Data Hub.
  5. Runs the analyses of the apps that exist (Assortment now; Stock and Pricing later).
  6. Prints the login details.

Run from the repo root (venv active):
    python tools/make_demo_data.py      # once, makes the CSV files
    python tools/setup_demo.py          # uses DATABASE_URL from .env

Use another database:  python tools/setup_demo.py --database-url "postgresql://..."
Demo password: --password, or DEMO_PASSWORD in .env (default below; demo use only).
"""

import argparse
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

STORE_NAME = "Al-Noor Mart"
BRANCHES = [("BR01", "Gulshan"), ("BR02", "DHA"), ("BR03", "Saddar")]
DEMO_DIR = ROOT / "ml" / "data" / "demo"
DEFAULT_PASSWORD = "AlNoor-Demo-2027"
FILES = [("products", "products.csv"), ("sales", "sales.csv"), ("stock", "stock.csv")]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Create or reset the Al-Noor Mart demo store.")
    parser.add_argument("--database-url", help="default: DATABASE_URL from .env")
    parser.add_argument("--password", help="password for the demo users")
    parser.add_argument("--skip-analysis", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.database_url:
        os.environ["DATABASE_URL"] = args.database_url
    os.environ.setdefault("SCHEDULER_ENABLED", "false")

    # Import after DATABASE_URL is set: settings are read on import.
    from sqlalchemy import delete, select

    from core.backend.config import settings
    from core.backend.database import SessionLocal
    from core.backend.datahub.mapping import guess_mapping
    from core.backend.datahub.models import ColumnMapping, Upload
    from core.backend.datahub.reader import read_table
    from core.backend.datahub.service import run_upload
    from core.backend.models import (
        Branch,
        Role,
        Store,
        User,
        UserAppAccess,
        UserBranchAccess,
        UserPermission,
    )
    from core.backend.security import hash_password

    missing = [name for _, name in FILES if not (DEMO_DIR / name).exists()]
    if missing:
        print(f"Missing {', '.join(missing)} in {DEMO_DIR}. Run: python tools/make_demo_data.py")
        return 1
    password = args.password or os.getenv("DEMO_PASSWORD") or DEFAULT_PASSWORD
    started = time.perf_counter()

    with SessionLocal() as db:
        old = db.scalar(select(Store).where(Store.name == STORE_NAME))
        if old:
            print(f"Removing the old {STORE_NAME} and all its data ...")
            # A plain DELETE: every table has ON DELETE CASCADE on store_id, so the database
            # removes the data (the ORM would try to unlink the branches first and fail).
            db.execute(delete(Store).where(Store.id == old.id))
            db.commit()

        store = Store(name=STORE_NAME, country="PK", currency="PKR", timezone="Asia/Karachi")
        db.add(store)
        db.flush()
        branches = [Branch(store_id=store.id, code=c, name=n) for c, n in BRANCHES]
        db.add_all(branches)
        db.flush()

        logins = []
        admin_email = (settings.super_admin_email or "admin@retailyst.local").lower()
        if not db.scalar(select(User).where(User.email == admin_email)):
            db.add(
                User(
                    email=admin_email,
                    full_name="Super Admin",
                    role=Role.SUPER_ADMIN,
                    password_hash=hash_password(settings.super_admin_password or password),
                )
            )
        logins.append(("Super Admin", admin_email, "SUPER_ADMIN_PASSWORD in .env"))

        owner = User(
            store_id=store.id,
            email="owner@alnoor.demo",
            full_name="Ayesha Khan (Store Admin)",
            role=Role.STORE_ADMIN,
            password_hash=hash_password(password),
        )
        manager = User(
            store_id=store.id,
            email="gulshan@alnoor.demo",
            full_name="Bilal Ahmed (Gulshan manager)",
            role=Role.STAFF,
            password_hash=hash_password(password),
        )
        for email in (owner.email, manager.email):
            existing = db.scalar(select(User).where(User.email == email))
            if existing:  # left over from another store with the same demo emails
                db.delete(existing)
        db.flush()
        db.add_all([owner, manager])
        db.flush()
        db.add_all(
            UserAppAccess(user_id=manager.id, app_key=k)
            for k in ("assortment", "stock", "pricing", "assistant")
        )
        db.add(UserBranchAccess(user_id=manager.id, branch_id=branches[0].id))
        db.add(UserPermission(user_id=manager.id, can_upload=False))
        logins += [
            ("Store Admin", owner.email, password),
            ("Branch manager (Gulshan only)", manager.email, password),
        ]
        db.commit()

        for kind, name in FILES:
            content = (DEMO_DIR / name).read_bytes()
            columns = list(read_table(content, name, nrows=1).columns)
            mapping = guess_mapping(columns, kind)
            db.add(ColumnMapping(store_id=store.id, kind=kind, mapping=mapping))
            upload = Upload(
                store_id=store.id,
                user_id=owner.id,
                file_name=name,
                kind=kind,
                status="processing",
                mapping=mapping,
            )
            db.add(upload)
            db.commit()
            t0 = time.perf_counter()
            run_upload(db, upload, content)
            db.commit()
            print(
                f"Uploaded {name:13} rows {upload.rows_total:>7,}  loaded {upload.rows_ok:>7,}  "
                f"rejected {upload.rows_bad:>3}  ({time.perf_counter() - t0:.0f} s)"
            )

        if not args.skip_analysis:
            for name, runner in analysis_steps():
                t0 = time.perf_counter()
                print(f"{name}: {runner(db, store)}  ({time.perf_counter() - t0:.0f} s)")

    print(f"\nDone in {time.perf_counter() - started:.0f} s. Log in at the app with:")
    for role, email, secret in logins:
        print(f"  {role:30} {email:28} {secret}")
    return 0


def analysis_steps():
    """(name, function) for each app that has <app>_app/backend/demo.py with run_demo_analysis."""
    import importlib

    steps = []
    for package, name in [
        ("assortment_app", "Assortment"),
        ("stock_app", "Stock"),
        ("pricing_app", "Pricing"),
    ]:
        try:
            module = importlib.import_module(f"{package}.backend.demo")
        except ModuleNotFoundError:
            continue
        steps.append((name, module.run_demo_analysis))
    return steps


if __name__ == "__main__":
    sys.exit(main())
