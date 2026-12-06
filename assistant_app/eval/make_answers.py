"""Compute the correct answers of the AI Assistant test set with OUR code, from the database.

For every question in questions.json it runs the same tool functions the assistant uses
(assistant_app/backend/registry.run_tool), logged in as the Store Admin of the demo store
"Al-Noor Mart" (owner@alnoor.demo), and keeps the numbers and product names an answer must
contain. The result is saved in answers.json. No LLM is used here.

Periods like "yesterday" depend on the day you run it, so run it on the same day as the
evaluation (ml/eval/assistant_eval.py does this by itself unless --use-saved is given).

Needs: all migrations (Stock and Pricing tables) and the demo store. From the repo root:
    python -m alembic upgrade head
    python tools/make_demo_data.py
    python tools/setup_demo.py
    python assistant_app/eval/make_answers.py
Use another database: --database-url "postgresql://..."
"""

import argparse
import json
import os
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

EVAL_DIR = Path(__file__).resolve().parent
QUESTIONS = EVAL_DIR / "questions.json"
ANSWERS = EVAL_DIR / "answers.json"
NEEDED_TABLES = ("forecast_runs", "reorder_items", "pricing_runs", "price_suggestions")

_TOKEN = re.compile(r"\[(\*|\d+)\]|\.?([A-Za-z_]+)")


def extract(data: Any, path: str) -> list[Any]:
    """Values at a path like 'items[*].product', '[0].sales' or 'result.total'."""
    values = [data]
    for index, key in _TOKEN.findall(path):
        nxt: list[Any] = []
        for value in values:
            if key:
                if isinstance(value, dict) and value.get(key) is not None:
                    nxt.append(value[key])
            elif isinstance(value, list):
                if index == "*":
                    nxt.extend(value)
                elif int(index) < len(value):
                    nxt.append(value[int(index)])
        values = nxt
    return [v for v in values if v is not None and v != ""]


def load_questions() -> dict:
    return json.loads(QUESTIONS.read_text(encoding="utf-8"))


def missing_tables(db) -> list[str]:
    from sqlalchemy import text

    return [
        t
        for t in NEEDED_TABLES
        if db.execute(text("SELECT to_regclass(:t)"), {"t": t}).scalar() is None
    ]


def demo_user(db, email: str):
    from sqlalchemy import select

    from core.backend.models import User

    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        raise SystemExit(f"User {email} not found. Run: python tools/setup_demo.py")
    return user


def compute(db, user, questions: dict) -> dict:
    """Expected numbers and names for every question, from our own tools."""
    from assistant_app.backend.registry import offered_tools, run_tool
    from core.backend.models import Store
    from core.backend.sales_tools import store_today

    offered = offered_tools(db, user)
    out = []
    for q in questions["questions"]:
        expected: dict[str, Any] = {
            "id": q["id"],
            "kind": q["kind"],
            "numbers": [],
            "names": [],
            "no_data": False,
            "errors": [],
        }
        empty_checks = 0
        for check in q["checks"]:
            result = run_tool(db, user, check["tool"], check["args"], offered)
            if not result.ok:
                expected["errors"].append(f"{check['tool']}: {result.error}")
                empty_checks += 1
                continue
            numbers = [v for p in check["numbers"] for v in extract(result.data, p)]
            names = [v for p in check["names"] for v in extract(result.data, p)]
            if check["numbers"] + check["names"] and not numbers + names:
                empty_checks += 1
            expected["numbers"] += [float(n) for n in numbers if isinstance(n, int | float)]
            expected["names"] += [str(n) for n in names]
        expected["no_data"] = bool(q["checks"]) and empty_checks == len(q["checks"])
        out.append(expected)
    store = db.get(Store, user.store_id)
    return {
        "store": questions["store"],
        "user": questions["user"],
        "computed_on": store_today(store).isoformat(),
        "answers": out,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Compute the correct answers of the test set.")
    parser.add_argument("--database-url", help="default: DATABASE_URL from .env")
    parser.add_argument("--out", default=str(ANSWERS))
    args = parser.parse_args()
    if args.database_url:
        os.environ["DATABASE_URL"] = args.database_url
    os.environ.setdefault("SCHEDULER_ENABLED", "false")

    from core.backend.database import SessionLocal

    questions = load_questions()
    with SessionLocal() as db:
        missing = missing_tables(db)
        if missing:
            print(f"Missing tables: {', '.join(missing)}. Run: python -m alembic upgrade head")
            return 1
        answers = compute(db, demo_user(db, questions["user"]), questions)
    Path(args.out).write_text(
        json.dumps(answers, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    no_data = sum(a["no_data"] for a in answers["answers"])
    print(f"Saved {len(answers['answers'])} answers to {args.out} ({no_data} with no data).")
    print(f"Computed on {answers['computed_on']} ({date.today().isoformat()} on this computer).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
