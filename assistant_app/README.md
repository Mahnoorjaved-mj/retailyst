# AI Assistant

The AI Assistant answers store questions in plain language. An LLM (Gemini, or Groq as fallback) picks from fixed read-only data tools, and our code runs them on the store's own data. Numbers always come from our code, never from the model.

## Folders

| Folder | What goes here |
|--------|----------------|
| `backend/` | API routes (`router.py`) and app logic |
| `frontend/` | App pages (`pages/`) and routes (`routes.tsx`), reached with the `@assistant` alias |
| `docs/` | App documentation |

## API prefix

`/api/v1/assistant`

## Docs

- [docs/README.md](docs/README.md) – what the app does and how it works
- [docs/criteria.md](docs/criteria.md) – when it is done and how it is measured
- [docs/api.md](docs/api.md) – endpoints
- [docs/integrations.md](docs/integrations.md) – external services

## Status

Placeholder page and `/ping` route only. Basic version built in Phase 5; explain, daily brief and WhatsApp in FYP-2.
