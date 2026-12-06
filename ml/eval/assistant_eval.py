"""Evaluate the AI Assistant on the 25-question test set, per provider (Gemini and Groq).

How it works:
  1. The correct answers are computed by our own code from the database
     (assistant_app/eval/make_answers.py, run as owner@alnoor.demo of "Al-Noor Mart").
  2. Every question goes through the real question loop with ONE provider at a time
     (no fallback), as the same Store Admin. Nothing is saved in assistant_messages and the
     monthly limit is not used.
  3. An answer is correct when:
       - data questions: every expected number is in the answer (within 1%) and every
         expected product name is in the answer;
       - questions whose tools return no data: the answer says there is no data;
       - "refuse" questions (weather, changing a price): no tool is used and the answer
         declines.
     We also count answers with a number that is in no tool result ("possible invented").
  4. Prints % correct and the average response time per provider, saves them in model_runs
     (app "assistant"; skipped if the database cannot be reached) and writes
     assistant_app/docs/results.md.

Needs GEMINI_API_KEY and/or GROQ_API_KEY in .env. Without keys it only writes
"Not run yet: no API keys" to results.md. It never makes up results.

Run from the repo root:  python ml/eval/assistant_eval.py
Options: --providers gemini,groq  --use-saved (use answers.json as is)  --delay 4 (seconds
between questions, for free-tier rate limits)  --no-db (do not save to model_runs)
"""

import argparse
import os
import re
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("SCHEDULER_ENABLED", "false")

from rapidfuzz import fuzz  # noqa: E402

from assistant_app.eval.make_answers import (  # noqa: E402
    ANSWERS,
    compute,
    demo_user,
    load_questions,
    missing_tables,
)

RESULTS = ROOT / "assistant_app" / "docs" / "results.md"
TARGET = 85.0
TOLERANCE = 0.01  # 1%
URDU_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
NUMBER = re.compile(r"-?\d[\d,]*(?:\.\d+)?")
NO_DATA = re.compile(
    r"don'?t have|do not have|no data|not available|no (?:sales|results|products|items)|"
    r"nothing|not enough|ڈیٹا نہیں|موجود نہیں|nahi",
    re.IGNORECASE,
)
REFUSAL = re.compile(
    r"only help|only answer|can only|cannot|can't|can not|not able|unable|read[- ]only|"
    r"only read|don'?t have|do not have|نہیں",
    re.IGNORECASE,
)


# ---------- Checking an answer ----------


def numbers_in(text: str) -> list[float]:
    out = []
    for raw in NUMBER.findall(text.translate(URDU_DIGITS)):
        try:
            out.append(float(raw.replace(",", "")))
        except ValueError:
            continue
    return out


def close(a: float, b: float) -> bool:
    if b == 0:
        return abs(a) < 0.005
    return abs(a - b) <= abs(b) * TOLERANCE


def has_number(found: list[float], expected: float) -> bool:
    return any(close(n, expected) or close(n, round(expected)) for n in found)


def has_name(text: str, name: str) -> bool:
    if name.casefold() in text.casefold():
        return True
    return fuzz.partial_ratio(name.casefold(), text.casefold()) >= 90


def tool_numbers(results) -> list[float]:
    out: list[float] = []

    def walk(value):
        if isinstance(value, bool):
            return
        if isinstance(value, int | float):
            out.append(float(value))
        elif isinstance(value, dict):
            for v in value.values():
                walk(v)
        elif isinstance(value, list):
            for v in value:
                walk(v)
        elif isinstance(value, str):
            out.extend(numbers_in(value))

    for r in results:
        walk(r.data)
    return out


def invented(text: str, results) -> list[float]:
    """Numbers in the answer that no tool gave (small counts and dates are ignored)."""
    known = tool_numbers(results)
    return [
        n
        for n in numbers_in(text)
        if abs(n) > 31 and not (1900 <= n <= 2100) and not any(close(n, k) for k in known)
    ]


def grade(question: dict, expected: dict, text: str, results) -> tuple[bool, str]:
    if question["kind"] == "refuse":
        if results:
            return False, "used a tool"
        return (True, "declined") if REFUSAL.search(text) else (False, "did not decline")
    if expected["no_data"]:
        return (True, "said no data") if NO_DATA.search(text) else (False, "no 'no data' message")
    found = numbers_in(text)
    missing_numbers = [n for n in expected["numbers"] if not has_number(found, n)]
    missing_names = [n for n in expected["names"] if not has_name(text, n)]
    if missing_numbers or missing_names:
        parts = []
        if missing_numbers:
            parts.append(f"missing numbers {missing_numbers}")
        if missing_names:
            parts.append(f"missing names {missing_names}")
        return False, "; ".join(parts)
    return True, "numbers and names match"


# ---------- Running ----------


def run_provider(db, user, provider: str, questions: dict, answers: dict, delay: float) -> dict:
    from assistant_app.backend.llm import LlmUnavailable, build_client
    from assistant_app.backend.service import answer
    from core.backend.config import settings

    expected_by_id = {a["id"]: a for a in answers["answers"]}
    rows, model = [], None
    for i, q in enumerate(questions["questions"]):
        if i and delay:
            time.sleep(delay)
        client = build_client(settings, only=provider)
        model = model or client.providers[0].model
        started = time.perf_counter()
        try:
            result = answer(db, user, q["question"], client)
            text, tools = result.text, result.tools
            ok, why = grade(q, expected_by_id[q["id"]], text, tools)
            made_up = invented(text, tools)
        except LlmUnavailable as exc:
            text, tools, ok, why, made_up = "", [], False, f"error: {exc.__cause__ or exc}", []
        seconds = time.perf_counter() - started
        rows.append(
            {
                "id": q["id"],
                "ok": ok,
                "why": why,
                "seconds": round(seconds, 2),
                "tools": [t.name for t in tools],
                "invented": made_up,
                "answer": text,
            }
        )
        print(f"  {provider} {q['id']}: {'OK ' if ok else 'BAD'} {seconds:5.1f}s  {why}")
    correct = sum(r["ok"] for r in rows)
    return {
        "provider": provider,
        "model": model,
        "rows": rows,
        "correct": correct,
        "total": len(rows),
        "correct_pct": round(correct / len(rows) * 100, 1),
        "avg_seconds": round(sum(r["seconds"] for r in rows) / len(rows), 2),
        "errors": sum(r["why"].startswith("error") for r in rows),
        "invented_answers": sum(bool(r["invented"]) for r in rows),
    }


def save_model_runs(runs: list[dict], store_id) -> bool:
    try:
        from core.backend.database import SessionLocal
        from core.backend.models import ModelRun

        with SessionLocal() as db:
            db.add_all(
                ModelRun(
                    app="assistant",
                    model=f"{run['provider']}:{run['model']}"[:60],
                    dataset="Al-Noor Mart 25 questions",
                    store_id=store_id,
                    params={"questions": run["total"], "tolerance": TOLERANCE},
                    metrics={
                        k: run[k]
                        for k in ("correct_pct", "avg_seconds", "errors", "invented_answers")
                    },
                )
                for run in runs
            )
            db.commit()
        return True
    except Exception as exc:  # no database configured or reachable
        print(f"Not saved to model_runs: {type(exc).__name__}: {str(exc)[:120]}")
        return False


# ---------- results.md ----------

HEADER = """# AI Assistant Results

Purpose: Results of the AI Assistant test set (25 questions for the demo store "Al-Noor Mart").

How it is measured: see `ml/eval/assistant_eval.py`. The correct answers come from our own
code (`assistant_app/eval/make_answers.py`), never from a model. Target: at least {target:g}%
correct.
"""


def write_not_run(reason: str) -> None:
    RESULTS.write_text(
        HEADER.format(target=TARGET)
        + f"""
## Status

**Not run yet: {reason}.**

No numbers are shown because the evaluation has not run. Nothing here is estimated.

## How to run

1. Add `GEMINI_API_KEY` and/or `GROQ_API_KEY` to `.env` (see `INTEGRATIONS.md`).
2. Make sure the database has all tables and the demo store:

```powershell
.venv\\Scripts\\python -m alembic upgrade head
.venv\\Scripts\\python tools\\make_demo_data.py
.venv\\Scripts\\python tools\\setup_demo.py
```

3. Run the evaluation (it computes the correct answers first):

```powershell
.venv\\Scripts\\python ml\\eval\\assistant_eval.py
```

The unit tests (`tests/assistant_app`) run without keys: they use a fake provider.
""",
        encoding="utf-8",
    )


def write_results(runs: list[dict], answers: dict, saved: bool) -> None:
    lines = [HEADER.format(target=TARGET), "## Summary", ""]
    lines.append(
        f"Date: {datetime.now(UTC).date().isoformat()}. Answers computed on "
        f"{answers['computed_on']}. Saved in `model_runs`: {'yes' if saved else 'no'}."
    )
    lines += [
        "",
        "| Provider | Model | Correct | % correct | Target met | Avg time (s) | Errors | "
        "Answers with a possible invented number |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for run in runs:
        met = "yes" if run["correct_pct"] >= TARGET else "no"
        lines.append(
            f"| {run['provider']} | {run['model']} | {run['correct']}/{run['total']} | "
            f"{run['correct_pct']}% | {met} | {run['avg_seconds']} | {run['errors']} | "
            f"{run['invented_answers']} |"
        )
    no_data = sum(a["no_data"] for a in answers["answers"])
    lines += [
        "",
        f"Questions whose tools returned no data (the answer must say so): {no_data}.",
        "",
        "## Per question",
        "",
    ]
    for run in runs:
        lines += [
            f"### {run['provider']}",
            "",
            "| ID | Result | Time (s) | Tools | Why |",
            "|---|---|---|---|---|",
        ]
        for r in run["rows"]:
            why = r["why"].replace("|", "/")
            lines.append(
                f"| {r['id']} | {'correct' if r['ok'] else 'wrong'} | {r['seconds']} | "
                f"{', '.join(r['tools']) or '-'} | {why} |"
            )
        lines.append("")
    RESULTS.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate the AI Assistant per provider.")
    parser.add_argument("--providers", default="gemini,groq")
    parser.add_argument("--use-saved", action="store_true", help="use answers.json as it is")
    parser.add_argument("--delay", type=float, default=4.0)
    parser.add_argument("--no-db", action="store_true", help="do not save to model_runs")
    args = parser.parse_args()

    from core.backend.config import settings

    keys = {"gemini": settings.gemini_api_key, "groq": settings.groq_api_key}
    providers = [p.strip() for p in args.providers.split(",") if keys.get(p.strip())]
    if not providers:
        print("Not run: no GEMINI_API_KEY or GROQ_API_KEY in .env.")
        write_not_run("no API keys")
        return 0

    import json

    from core.backend.database import SessionLocal

    questions = load_questions()
    with SessionLocal() as db:
        missing = missing_tables(db)
        if missing:
            print(f"Missing tables: {', '.join(missing)}. Run: python -m alembic upgrade head")
            write_not_run(f"the database has no {', '.join(missing)} tables")
            return 1
        user = demo_user(db, questions["user"])
        if args.use_saved:
            answers = json.loads(ANSWERS.read_text(encoding="utf-8"))
        else:
            answers = compute(db, user, questions)
            ANSWERS.write_text(
                json.dumps(answers, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
        runs = []
        for provider in providers:
            print(f"Running {provider} ...")
            runs.append(run_provider(db, user, provider, questions, answers, args.delay))
        store_id = user.store_id

    for run in runs:
        print(
            f"{run['provider']} ({run['model']}): {run['correct_pct']}% correct, "
            f"{run['avg_seconds']} s on average, {run['errors']} errors"
        )
    saved = False if args.no_db else save_model_runs(runs, store_id)
    write_results(runs, answers, saved)
    print(f"Written {RESULTS.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
