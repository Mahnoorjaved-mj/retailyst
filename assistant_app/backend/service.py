"""The question loop, the monthly limit and the saved history.

Flow for one question:
  question -> model (with the tools this user may use) -> tool calls -> our code runs them
  -> small JSON results back to the model -> the model writes the answer.
At most 5 tool calls per question; after that the model must answer with what it has.
The assistant only reads data. It never changes anything.
"""

import json
import logging
import time
import uuid
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from assistant_app.backend.llm import LlmClient, LlmUnavailable, Message
from assistant_app.backend.models import AssistantMessage, AssistantSetting
from assistant_app.backend.registry import ToolResult, offered_tools, run_tool
from core.backend.access import user_branch_ids
from core.backend.config import settings
from core.backend.models import Branch, Store, User

log = logging.getLogger(__name__)

MAX_TOOL_CALLS = 5
MAX_ROUNDS = 8  # model calls per question (tool rounds + the final answer)
HISTORY_TURNS = 3  # earlier questions and answers of the same chat sent with a new question
MAX_QUESTION = 500
NO_ANSWER = "Sorry, I could not finish the answer. Please ask a shorter or simpler question."
LIMIT_REACHED = (
    "Your store has used all {limit} AI Assistant questions for this month. "
    "The limit starts again on {reset}."
)
FAILED = "Something went wrong while answering. Please try again."

RULES = """Rules:
1. Answer only questions about this store's data. For anything else, say that you can only \
help with this store's data.
2. Every number in your answer must come from a tool result. Never guess, estimate or \
calculate new numbers (no sums, differences or percentages of your own). You may repeat and \
round numbers from the tools.
3. If a tool returns no data, or no tool fits the question, say "I don't have that data." \
(in the user's language).
4. Reply in the user's language: Urdu script for Urdu, Roman Urdu for Roman Urdu, otherwise \
English. Keep product names as they are.
5. Keep answers short: 1 to 4 sentences. For a list, a small markdown table (at most 10 rows) \
or a short bullet list is fine.
6. Always say the period and the branch the numbers are for.
7. You can only read data. You cannot change prices, orders, stock or settings. If asked, \
say so.
8. If a product name matches more than one product, ask the user which one they mean.
9. Use as few tool calls as you need (at most 5)."""


class LimitReached(Exception):
    pass


class ConversationNotFound(Exception):
    pass


@dataclass
class Answer:
    text: str
    tools: list[ToolResult] = field(default_factory=list)
    provider: str | None = None
    model: str | None = None
    tokens_in: int = 0
    tokens_out: int = 0
    duration_ms: int = 0


# ---------- Prompt ----------


def system_prompt(db: Session, user: User, today: date | None = None) -> str:
    store = db.get(Store, user.store_id)
    today = today or datetime.now(ZoneInfo(store.timezone)).date()
    allowed = user_branch_ids(db, user)
    branches = db.execute(
        select(Branch.code, Branch.name).where(Branch.id.in_(allowed)).order_by(Branch.code)
    ).all()
    branch_text = ", ".join(f"{code} {name}" for code, name in branches) or "none"
    return (
        f'You are the AI Assistant of Retailyst for the store "{store.name}". '
        f"Today is {today.isoformat()} ({today.strftime('%A')}). "
        f"Money is in {store.currency}. Branches this user can see: {branch_text}.\n\n{RULES}"
    )


# ---------- The loop ----------


def answer(
    db: Session,
    user: User,
    question: str,
    client: LlmClient,
    history: list[Message] | None = None,
    today: date | None = None,
) -> Answer:
    """Answer one question. Raises LlmUnavailable when no provider can answer."""
    started = time.perf_counter()
    offered = offered_tools(db, user)
    specs = [tool.spec for tool in offered]
    messages = [
        Message("system", system_prompt(db, user, today)),
        *(history or []),
        Message("user", question),
    ]
    out = Answer(text=NO_ANSWER)
    calls = 0
    for _ in range(MAX_ROUNDS):
        choice = "auto" if calls < MAX_TOOL_CALLS else "none"
        reply = client.complete(messages, specs, choice)
        out.provider, out.model = reply.provider, reply.model
        out.tokens_in += reply.tokens_in
        out.tokens_out += reply.tokens_out
        if reply.tool_calls and calls < MAX_TOOL_CALLS:
            messages.append(Message("assistant", reply.text, list(reply.tool_calls)))
            for tool_call in reply.tool_calls:
                if calls >= MAX_TOOL_CALLS:
                    content = {
                        "ok": False,
                        "error": "Tool call limit reached. Answer now with the data you have.",
                    }
                else:
                    result = run_tool(db, user, tool_call.name, tool_call.args, offered)
                    out.tools.append(result)
                    calls += 1
                    content = result.for_model()
                messages.append(
                    Message(
                        "tool",
                        json.dumps(content, ensure_ascii=False, default=str),
                        tool_call_id=tool_call.id,
                        name=tool_call.name,
                    )
                )
            continue
        if reply.text:
            out.text = reply.text
        break
    out.duration_ms = int((time.perf_counter() - started) * 1000)
    return out


# ---------- Monthly limit ----------


def month_start(store: Store, now: datetime | None = None) -> datetime:
    local = (now or datetime.now(UTC)).astimezone(ZoneInfo(store.timezone))
    return local.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def next_month_start(store: Store, now: datetime | None = None) -> date:
    start = month_start(store, now).date()
    return date(start.year + start.month // 12, start.month % 12 + 1, 1)


def monthly_limit(db: Session, store_id: uuid.UUID) -> int:
    row = db.get(AssistantSetting, store_id)
    return row.monthly_questions if row else settings.assistant_monthly_questions


def used_this_month(db: Session, store: Store) -> int:
    """Answered questions this month (failed and blocked ones do not count)."""
    return db.scalar(
        select(func.count())
        .select_from(AssistantMessage)
        .where(
            AssistantMessage.store_id == store.id,
            AssistantMessage.status == "ok",
            AssistantMessage.created_at >= month_start(store),
        )
    )


def usage(db: Session, store: Store) -> dict:
    limit = monthly_limit(db, store.id)
    used = used_this_month(db, store)
    return {
        "used": used,
        "limit": limit,
        "remaining": max(limit - used, 0),
        "resets_on": next_month_start(store).isoformat(),
    }


# ---------- Ask (with saving) ----------


def _history(db: Session, user: User, conversation_id: uuid.UUID) -> list[Message]:
    rows = db.scalars(
        select(AssistantMessage)
        .where(
            AssistantMessage.user_id == user.id,
            AssistantMessage.conversation_id == conversation_id,
            AssistantMessage.status == "ok",
        )
        .order_by(AssistantMessage.created_at.desc())
        .limit(HISTORY_TURNS)
    ).all()
    out: list[Message] = []
    for row in reversed(rows):
        out += [Message("user", row.question), Message("assistant", row.answer or "")]
    return out


def check_conversation(db: Session, user: User, conversation_id: uuid.UUID) -> None:
    """A chat belongs to one user. Someone else's chat ID is treated as not found."""
    other = db.scalar(
        select(AssistantMessage.id)
        .where(
            AssistantMessage.conversation_id == conversation_id,
            AssistantMessage.user_id != user.id,
        )
        .limit(1)
    )
    if other is not None:
        raise ConversationNotFound("Chat not found.")


def tools_note(tools: list[ToolResult]) -> list[dict]:
    """What the user sees under an answer: the data used (successful tool calls only)."""
    return [{"tool": t.name, "period": t.period, "branch": t.branch} for t in tools if t.ok]


def ask(
    db: Session,
    user: User,
    question: str,
    conversation_id: uuid.UUID | None,
    client: LlmClient,
) -> dict:
    store = db.get(Store, user.store_id)
    question = question.strip()[:MAX_QUESTION]
    if conversation_id:
        check_conversation(db, user, conversation_id)
    conversation_id = conversation_id or uuid.uuid4()
    row = AssistantMessage(
        store_id=store.id,
        user_id=user.id,
        conversation_id=conversation_id,
        question=question,
        tools_used=[],
        tokens_in=0,
        tokens_out=0,
        duration_ms=0,
    )

    limit = monthly_limit(db, store.id)
    used = used_this_month(db, store)
    if used >= limit:
        row.status = "limit"
        row.error = "Monthly question limit reached."
        db.add(row)
        db.commit()
        reset = next_month_start(store).strftime("%d %B %Y").lstrip("0")
        raise LimitReached(LIMIT_REACHED.format(limit=limit, reset=reset))

    history = _history(db, user, conversation_id)
    try:
        result = answer(db, user, question, client, history)
    except LlmUnavailable as exc:
        row.status, row.error = "error", f"{exc.reason}: {exc.__cause__ or exc}"[:2000]
        db.add(row)
        db.commit()
        raise
    except Exception as exc:
        log.exception("Assistant failed")
        db.rollback()
        row.status, row.error = "error", f"{type(exc).__name__}: {exc}"[:2000]
        db.add(row)
        db.commit()
        raise LlmUnavailable(FAILED, "failed") from exc

    row.answer = result.text
    row.tools_used = [t.log_row() for t in result.tools]
    row.provider, row.model = result.provider, result.model
    row.tokens_in, row.tokens_out = result.tokens_in, result.tokens_out
    row.duration_ms = result.duration_ms
    row.status = "ok"
    db.add(row)
    db.commit()
    return {
        "id": row.id,
        "conversation_id": conversation_id,
        "answer": result.text,
        "tools_used": tools_note(result.tools),
        "provider": result.provider,
        "remaining_this_month": max(limit - used - 1, 0),
    }


def history(db: Session, user: User, conversation_id: uuid.UUID | None) -> dict:
    """The user's own messages of one chat. Without an ID: the user's latest chat."""
    if conversation_id is None:
        conversation_id = db.scalar(
            select(AssistantMessage.conversation_id)
            .where(AssistantMessage.user_id == user.id)
            .order_by(AssistantMessage.created_at.desc())
            .limit(1)
        )
    if conversation_id is None:
        return {"conversation_id": None, "messages": []}
    rows = db.scalars(
        select(AssistantMessage)
        .where(
            AssistantMessage.user_id == user.id,
            AssistantMessage.store_id == user.store_id,
            AssistantMessage.conversation_id == conversation_id,
        )
        .order_by(AssistantMessage.created_at)
        .limit(100)
    ).all()
    return {
        "conversation_id": conversation_id if rows else None,
        "messages": [
            {
                "id": r.id,
                "question": r.question,
                "answer": r.answer,
                "status": r.status,
                "tools_used": [
                    {"tool": t.get("name"), "period": t.get("period"), "branch": t.get("branch")}
                    for t in r.tools_used or []
                    if t.get("ok")
                ],
                "provider": r.provider,
                "created_at": r.created_at,
            }
            for r in rows
        ],
    }
