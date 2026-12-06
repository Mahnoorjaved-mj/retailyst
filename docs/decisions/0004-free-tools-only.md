# 0004 – Free tools only

Date: 2026-12-06
Status: Accepted

## Context

This is a student project with no budget. Paid services would also make it hard for the university or a pilot store to run the project later.

## Decision

Use only free tools, free plans and open-source libraries until deployment in July 2027.

## Why

- No cost for the team.
- Anyone can clone the repo and run it with free accounts.
- Open-source libraries (FastAPI, React, LightGBM, etc.) are well known and well documented.

## Consequences

- We accept free plan limits: Neon storage and sleep, LLM rate limits, WhatsApp test number only.
- We design around limits, for example by caching results in the database.
- Every external service is listed in [INTEGRATIONS.md](../../INTEGRATIONS.md) with its free plan notes.
- Any paid service needs a new ADR and team agreement.
