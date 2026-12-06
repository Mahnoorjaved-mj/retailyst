# AI Assistant Criteria

Purpose: Define when the AI Assistant app is done and how we measure it.

## Phase 1 – Done when

- [x] `GET /api/v1/assistant/ping` returns `{app: "assistant", status: "ok"}` for a logged-in user.
- [x] The same route returns 401 without a token.
- [x] A placeholder page is reachable from the main layout.

## Phase 5 (basic, web only) – Done when

- [x] A chat page sends questions and shows answers (markdown with small tables), a "Data used" note, "Thinking...", and the not set up, limit reached and busy states.
- [x] Suggested questions follow the apps and features the user can use.
- [x] The backend uses tool calling with a fixed list of 13 read-only tools.
- [x] Every number in an answer comes from a tool result (system prompt rule; checked in the evaluation as "possible invented numbers").
- [x] Only tools of apps and features that are on and that the user can open are offered.
- [x] Tools use the store from the token; branch access is checked inside every tool (staff with BR01 cannot get BR02 data, even if the model asks).
- [x] At most 5 tool calls per question.
- [x] If one provider hits a rate limit (429), times out or is down, the other one is tried once. Both fail or no key: a clear message, no crash.
- [x] "I don't have that data" when a tool returns nothing (system prompt rule; checked in the evaluation).
- [x] Every question is saved in `assistant_messages`; users see only their own history.
- [x] Monthly question limit per store; over the limit → 429.
- [x] Chat feature off → 403; app off → hidden in the sidebar and 403.
- [x] A 25-question test set with correct answers computed by our code exists (`assistant_app/eval/`).
- [ ] The test set is run on Gemini and Groq and reaches the target. **Not run yet: no API keys** (see [results.md](results.md)).

## FYP-2 – Done when

To be decided in FYP-2. Draft list:

- [ ] Explain changes in sales or margins.
- [ ] Daily brief and alerts.
- [ ] Daily brief sent on WhatsApp to a test number.

## Evaluation targets

| Metric | Target | How measured |
|--------|--------|--------------|
| Correct answers | At least **85%** on the 25-question test set, per provider | `ml/eval/assistant_eval.py`. Correct = every expected number in the answer (within 1%) and every expected product name; "no data" questions must say so; out-of-scope and "change something" questions must be declined without tools. Correct answers come from `assistant_app/eval/make_answers.py` (our own tools, as owner@alnoor.demo). |
| Response time | Reported (average seconds per question, per provider) | Same script |
| Invented numbers | 0 | Numbers in answers that appear in no tool result (counts and dates up to 31 ignored) |
| Cross-store and cross-branch leaks | 0 | Unit tests: other store's products never found, other branch refused inside tools |
