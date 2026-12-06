# AI Assistant

The AI Assistant answers store questions in plain language. An LLM (Gemini, or Groq as fallback) picks from fixed read-only data tools, and our code runs them on the store's own data. Numbers always come from our code, never from the model.

## Folders

| Folder | What goes here |
|--------|----------------|
| `backend/` | API routes (`router.py`), LLM adapter (`llm/`), tool registry, question loop |
| `frontend/` | App pages (`pages/`) and routes (`routes.tsx`), reached with the `@assistant` alias |
| `docs/` | App documentation |
| `eval/` | 25-question test set and `make_answers.py` (correct answers from our code) |

## API prefix

`/api/v1/assistant`

## Docs

- [docs/README.md](docs/README.md) – what the app does and how it works
- [docs/criteria.md](docs/criteria.md) – when it is done and how it is measured
- [docs/api.md](docs/api.md) – endpoints
- [docs/integrations.md](docs/integrations.md) – external services
- [docs/results.md](docs/results.md) – evaluation results

## Status

Phase 5 basic version built (web chat, 13 read-only tools, Gemini with Groq fallback, monthly limit, history). Real-provider evaluation not run yet: no API keys. Explain, daily brief and WhatsApp in FYP-2.
