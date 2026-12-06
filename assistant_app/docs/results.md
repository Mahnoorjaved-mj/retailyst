# AI Assistant Results

Purpose: Results of the AI Assistant test set (25 questions for the demo store "Al-Noor Mart").

How it is measured: see `ml/eval/assistant_eval.py`. The correct answers come from our own
code (`assistant_app/eval/make_answers.py`), never from a model. Target: at least 85%
correct.

## Status

**Not run yet: no API keys.**

No numbers are shown because the evaluation has not run. Nothing here is estimated.

## How to run

1. Add `GEMINI_API_KEY` and/or `GROQ_API_KEY` to `.env` (see `INTEGRATIONS.md`).
2. Make sure the database has all tables and the demo store:

```powershell
.venv\Scripts\python -m alembic upgrade head
.venv\Scripts\python tools\make_demo_data.py
.venv\Scripts\python tools\setup_demo.py
```

3. Run the evaluation (it computes the correct answers first):

```powershell
.venv\Scripts\python ml\eval\assistant_eval.py
```

The unit tests (`tests/assistant_app`) run without keys: they use a fake provider.
