# AI Assistant API

Purpose: List the AI Assistant app endpoints.

All routes are under `/api/v1/assistant`. Every route uses `require_access("assistant", ...)`: store active → app on → feature on → user has the app (ADR 0010), and needs a store user (a Super Admin gets 403). The store ID comes from the logged-in user. Nothing here changes store data; only the question log is written.

## Endpoints

| Method | Path | Feature | Description |
|--------|------|---------|-------------|
| GET | `/ping` | - | `{app: "assistant", status: "ok"}`. 401 without a token; 403 if the store is suspended, the app is off or the user lacks the app. |
| POST | `/ask` | `assistant.chat` | Answer one question. |
| GET | `/history` | `assistant.chat` | The user's own messages of one chat. |
| GET | `/suggested-questions` | `assistant.chat` | Example questions for the tools this user can use. |
| GET | `/usage` | `assistant.chat` | Questions used and left this month. |

### POST /ask

Body:

```json
{"question": "What were my sales last week?", "conversation_id": null}
```

`question`: 1 to 500 characters. `conversation_id`: leave empty for a new chat; send the ID from an earlier answer to continue it (the last 3 questions and answers of the chat are sent with the new question).

Reply 200:

```json
{
  "id": "3f0c...",
  "conversation_id": "9a1b...",
  "answer": "In the last 7 days (all branches) you sold PKR 1,250,000 in 3,120 bills ...",
  "tools_used": [{"tool": "sales_summary", "period": "last_7_days", "branch": "All branches"}],
  "provider": "gemini",
  "remaining_this_month": 287
}
```

`tools_used` lists the tools that returned data (for the "Data used" note).

Errors:

| Code | When |
|------|------|
| 403 | Store suspended, app or `assistant.chat` off, user lacks the app, or not a store user |
| 404 | `conversation_id` belongs to another user |
| 422 | Empty or too long question |
| 429 | Monthly limit reached: "Your store has used all N AI Assistant questions for this month. The limit starts again on 1 January 2027." |
| 503 | No API key ("The AI assistant is not set up yet ..."), or both providers failed ("The AI service is busy or not set up. Please try again later.") |

### GET /history?conversation_id=

Without `conversation_id`: the user's latest chat. Only the logged-in user's own messages are returned; another user's chat ID gives an empty list.

```json
{
  "conversation_id": "9a1b...",
  "messages": [
    {"id": "...", "question": "...", "answer": "...", "status": "ok",
     "tools_used": [{"tool": "sales_summary", "period": "last_7_days", "branch": "All branches"}],
     "provider": "gemini", "created_at": "2026-12-07T10:15:00Z"}
  ]
}
```

`status`: `ok`, `error` (not answered) or `limit` (blocked by the monthly limit; `answer` is null).

### GET /suggested-questions

A list of up to 6 strings, only for tools the user can use, with a real branch code and a popular product name, for example `["What were my sales last week?", "Which items should I reorder in BR01?", "Which products are below my minimum margin?", "What do customers buy with Tapal Danedar 950g?"]`.

### GET /usage

```json
{"used": 13, "limit": 300, "remaining": 287, "resets_on": "2027-01-01", "configured": true}
```

`used` counts answered questions of the whole store this month (store time zone). `configured` is false when no Gemini or Groq key is set.

Daily brief and WhatsApp endpoints: FYP-2.

Code: `assistant_app/backend/router.py`.
