# AI Assistant Criteria

Purpose: Define when the AI Assistant app is done and how we measure it.

## Phase 1 – Done when

- [ ] `GET /api/v1/assistant/ping` returns `{app: "assistant", status: "ok"}` for a logged-in user.
- [ ] The same route returns 401 without a token.
- [ ] A placeholder page is reachable from the main layout.

## Phase 5 (basic) – Done when

- [ ] A chat page sends questions and shows answers.
- [ ] The backend uses tool calling with a fixed list of read-only tools.
- [ ] Every number in an answer comes from a tool result.
- [ ] Tools use the store ID and access from the token.
- [ ] If Gemini fails or hits a rate limit, Groq is used.
- [ ] Clear message when the question cannot be answered with the tools.
- [ ] The app is hidden when it is turned off for a store.
- [ ] A 50-question test set with expected answers exists and is run.

## FYP-2 – Done when

To be decided in FYP-2. Draft list:

- [ ] Explain changes in sales or margins.
- [ ] Daily brief and alerts.
- [ ] Daily brief sent on WhatsApp to a test number.

## Evaluation targets

| Metric | Target | How measured |
|--------|--------|--------------|
| Correct answers | At least 85% on a 50-question test set | Each question has an expected answer from our own code. An answer is correct if the numbers and meaning match. |
| Invented numbers | 0 | Check every number in answers against tool results. |
| Cross-store leaks | 0 | Questions from store A user that try to reach store B data. |
