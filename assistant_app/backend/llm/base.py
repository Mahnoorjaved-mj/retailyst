"""Provider-neutral shapes for messages, tools and replies."""

from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

Role = Literal["system", "user", "assistant", "tool"]
ToolChoice = Literal["auto", "none"]

# Errors after which we try the other provider once.
FALLBACK_KINDS = frozenset({"rate_limit", "timeout", "unavailable"})


@dataclass
class ToolCall:
    id: str
    name: str
    args: dict[str, Any]
    # Gemini may send a "thought signature" with a call; it must be sent back unchanged.
    signature: str | None = None


@dataclass
class Message:
    role: Role
    content: str | None = None
    tool_calls: list[ToolCall] = field(default_factory=list)
    tool_call_id: str | None = None  # for role "tool"
    name: str | None = None  # tool name, for role "tool"


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    parameters: dict[str, Any]  # JSON schema (type object)


@dataclass
class LlmReply:
    text: str | None
    tool_calls: list[ToolCall]
    provider: str
    model: str
    tokens_in: int = 0
    tokens_out: int = 0


class LlmError(Exception):
    """A provider call failed. kind: rate_limit, timeout, unavailable, not_configured, error."""

    def __init__(self, kind: str, message: str, provider: str = "") -> None:
        super().__init__(message)
        self.kind = kind
        self.provider = provider

    @property
    def can_fall_back(self) -> bool:
        return self.kind in FALLBACK_KINDS


class Provider(Protocol):
    name: str
    model: str

    def complete(
        self, messages: list[Message], tools: list[ToolSpec], tool_choice: ToolChoice = "auto"
    ) -> LlmReply: ...
