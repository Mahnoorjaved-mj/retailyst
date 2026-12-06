# Decision Records

Purpose: List of architecture decision records (ADRs) for Retailyst and a template for new ones.

An ADR records one important technical choice: what we chose and why. We do not edit old ADRs. If a choice changes, we write a new ADR and mark the old one "Replaced by 00XX".

## List

| No. | Title | Status |
|-----|-------|--------|
| [0001](0001-modular-monolith.md) | Modular monolith | Accepted |
| [0002](0002-folders-by-app.md) | Folders by app (apps at the repo root) | Accepted, changed |
| [0003](0003-neon-postgres.md) | Neon PostgreSQL | Accepted |
| [0004](0004-free-tools-only.md) | Free tools only | Accepted |
| [0005](0005-no-docker-no-redis-at-start.md) | No Docker and no Redis at the start | Accepted |
| [0006](0006-gemini-and-groq-free-llms.md) | Gemini and Groq free LLMs | Accepted |
| [0007](0007-deploy-at-the-end.md) | Deploy at the end | Accepted |
| [0008](0008-core-folder-name.md) | Core folder name | Accepted |
| [0009](0009-upload-limits.md) | Upload limits | Accepted |
| [0010](0010-feature-registry-and-access-order.md) | Feature registry and access order | Accepted |
| [0011](0011-no-automatic-product-merge.md) | No automatic product merge | Accepted |
| [0012](0012-clean-root.md) | Clean repo root | Accepted |
| [0013](0013-pos-webhook-hmac.md) | POS webhook with HMAC signatures | Accepted |
| [0014](0014-stale-flag-and-scheduler.md) | Stale flag and scheduler for reruns | Accepted |
| [0015](0015-assortment-storage-caps.md) | Assortment storage caps and one run for all modes | Accepted |
| [0016](0016-stock-forecasting.md) | Stock forecasting | Accepted |
| [0017](0017-pricing-suggestions.md) | Pricing suggestions | Accepted |
| [0018](0018-token-storage.md) | Token storage, refresh rotation and login limits | Accepted |
| [0019](0019-ai-assistant-tool-calling.md) | AI Assistant tool calling with Gemini and Groq | Accepted |

App-level choices (for one app only) go in that app's `docs/decisions.md`, not here.

## How to add one

1. Copy the template below into a new file `NNNN-short-title.md` (next free number).
2. Fill every section in short sentences.
3. Add a row to the list above.
4. Open a pull request. A teammate reviews it.

## Template

```markdown
# NNNN – Short title

Date: YYYY-MM-DD
Status: Proposed | Accepted | Replaced by NNNN

## Context
What problem or question do we face?

## Decision
What did we choose?

## Why
Main reasons. Other options we looked at.

## Consequences
What becomes easier, what becomes harder, what we must watch.
```
