"""AI Assistant API. Mounted at /api/v1/assistant in core/backend/main.py.

Every route checks access with require_access("assistant", ...) (ADR 0010) and needs a store
user. The store always comes from the logged-in user. The assistant only reads data.
"""

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from assistant_app.backend import service
from assistant_app.backend.llm import LlmClient, LlmUnavailable, build_client
from assistant_app.backend.registry import offered_tools
from assistant_app.backend.suggest import suggested_questions
from core.backend.config import settings
from core.backend.deps import DbSession, require_access
from core.backend.models import Store, User

router = APIRouter(tags=["assistant"])

APP = "assistant"
FEATURE = "assistant.chat"


def access(feature: str | None = None):
    """Dependency: access check for this feature, and the user must belong to a store."""
    checker = require_access(APP, feature)

    def store_user(user: Annotated[User, Depends(checker)]) -> User:
        if user.store_id is None:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Open the app as a store user.")
        return user

    return Annotated[User, Depends(store_user)]


AppUser = access()
ChatUser = access(FEATURE)


def get_llm_client() -> LlmClient:
    """A new client per question (it remembers a fallback switch). Tests override this."""
    return build_client(settings)


LlmClientDep = Annotated[LlmClient, Depends(get_llm_client)]


# ---------- Shapes ----------


class AskIn(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    conversation_id: uuid.UUID | None = None


class DataUsed(BaseModel):
    tool: str
    period: str | None
    branch: str | None


class AskOut(BaseModel):
    id: uuid.UUID
    conversation_id: uuid.UUID
    answer: str
    tools_used: list[DataUsed]
    provider: str | None
    remaining_this_month: int


class HistoryMessage(BaseModel):
    id: uuid.UUID
    question: str
    answer: str | None
    status: str
    tools_used: list[DataUsed]
    provider: str | None
    created_at: datetime


class HistoryOut(BaseModel):
    conversation_id: uuid.UUID | None
    messages: list[HistoryMessage]


class UsageOut(BaseModel):
    used: int
    limit: int
    remaining: int
    resets_on: str
    configured: bool


# ---------- Routes ----------


@router.get("/ping")
def ping(user: AppUser) -> dict:
    """Placeholder route kept for health checks of the app."""
    return {"app": APP, "status": "ok"}


@router.post("/ask")
def ask(body: AskIn, user: ChatUser, db: DbSession, client: LlmClientDep) -> AskOut:
    """Answer one question with the store's data. Read-only."""
    if not body.question.strip():
        raise HTTPException(422, "Please type a question.")
    try:
        result = service.ask(db, user, body.question, body.conversation_id, client)
    except service.ConversationNotFound as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except service.LimitReached as exc:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, str(exc)) from exc
    except LlmUnavailable as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from exc
    return AskOut.model_validate(result)


@router.get("/history")
def history(user: ChatUser, db: DbSession, conversation_id: uuid.UUID | None = None) -> HistoryOut:
    """The user's own messages of one chat (default: the latest chat). Never other users'."""
    return HistoryOut.model_validate(service.history(db, user, conversation_id))


@router.get("/suggested-questions")
def suggested(user: ChatUser, db: DbSession) -> list[str]:
    """Example questions for the tools this user can use."""
    return suggested_questions(db, user, offered_tools(db, user))


@router.get("/usage")
def usage(user: ChatUser, db: DbSession, client: LlmClientDep) -> UsageOut:
    """Questions used and left this month for the store, and whether an AI key is set."""
    store = db.get(Store, user.store_id)
    return UsageOut(**service.usage(db, store), configured=client.configured)
