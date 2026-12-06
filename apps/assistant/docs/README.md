# AI Assistant

Purpose: Describe the AI Assistant app, which answers store questions in plain language using the store's own data.

## What it does

The assistant lets owners ask questions like "Which products sold less this week at the Gulshan branch?" and get a short, correct answer. It also explains changes and sends a daily brief with alerts.

## Who uses it

| Role | Uses it to |
|------|------------|
| Store admin | Ask questions, read the daily brief, get alerts. |
| Staff | Ask questions about the apps and branches they have access to. |

## Features in FYP scope

| Feature | Phase |
|---------|-------|
| Answer questions in plain language with fixed read-only data tools | 5 (basic) |
| Explain changes (why sales or margins moved) | FYP-2 |
| Daily brief and alerts | FYP-2 |
| WhatsApp delivery (Meta Cloud API test number) | FYP-2 |

## How it works

1. The user types a question.
2. The backend sends the question and a list of our data tools to the LLM (Gemini, or Groq as fallback).
3. The LLM picks a tool and its inputs (for example "top products, branch X, last 7 days").
4. Our code checks the inputs and runs the tool on the user's own store data. The store ID comes from the token.
5. The tool returns exact numbers.
6. The LLM writes a short answer using only those numbers.
7. The answer is shown with the numbers it used.

Numbers always come from our code, never from the model.

## Data it needs

- Read access to the same data as the other apps: sales, products, branches, forecasts, margins.
- Only through fixed read-only tools. The model never writes SQL and never changes data.
- The user's app and branch access limits what tools can return.

## Phase

Basic version in Phase 5 (25–31 Jan 2027). Explain, daily brief and WhatsApp in FYP-2. Phase 1 has a placeholder page and `/ping` route only.

## Other docs

- [decisions.md](decisions.md) – choices made for this app
- [criteria.md](criteria.md) – when it is done and how it is measured
- [api.md](api.md) – endpoints
- [integrations.md](integrations.md) – external services
