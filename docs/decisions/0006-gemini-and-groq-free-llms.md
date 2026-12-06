# 0006 – Gemini and Groq free LLMs

Date: 2026-12-06
Status: Accepted

## Context

The AI Assistant app answers store owners' questions in plain language. It needs a large language model (LLM) that supports tool calling. We have no budget.

## Decision

- Use the Google Gemini API (free key from Google AI Studio) as the main LLM.
- Use the Groq API (free key) as the second option and fallback.
- The model only picks tools. All numbers come from our own read-only data tools.

## Why

- Both offer free keys with tool calling.
- Two providers mean the assistant still works if one hits a rate limit or is down.
- Keeping numbers in our code means answers are correct and testable, even if the model makes mistakes in wording.
- Running a local model was too heavy for our laptops.

## Consequences

- Env vars: `GEMINI_API_KEY`, `GROQ_API_KEY`. Setup in [INTEGRATIONS.md](../../INTEGRATIONS.md).
- Free limits (requests per minute and per day) can change. We must handle rate-limit errors.
- Store data is sent to a third party, so we send only the small result the tool returns, not raw tables.
- Built in Phase 5.
