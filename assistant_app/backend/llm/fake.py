"""A provider for tests: scripted replies, no network.

Each step of the script is an LlmReply, an LlmError (raised), or a function
(messages, tools, tool_choice) -> LlmReply. Every call is recorded in `calls`.
"""

from collections.abc import Callable, Iterable
from typing import Any

from assistant_app.backend.llm.base import (
    LlmError,
    LlmReply,
    Message,
    ToolCall,
    ToolChoice,
    ToolSpec,
)

Step = LlmReply | LlmError | Callable[[list[Message], list[ToolSpec], ToolChoice], LlmReply]


def text(answer: str) -> LlmReply:
    """A step that answers with this text."""
    return LlmReply(text=answer, tool_calls=[], provider="fake", model="fake-1")


def call(name: str, args: dict[str, Any] | None = None, call_id: str | None = None) -> LlmReply:
    """A step that asks for one tool call."""
    return LlmReply(
        text=None,
        tool_calls=[ToolCall(id=call_id or f"call_{name}", name=name, args=args or {})],
        provider="fake",
        model="fake-1",
        tokens_in=10,
        tokens_out=5,
    )


class FakeProvider:
    def __init__(self, script: Iterable[Step] = (), name: str = "fake", model: str = "fake-1"):
        self.script = list(script)
        self.name = name
        self.model = model
        self.calls: list[dict[str, Any]] = []

    def complete(
        self, messages: list[Message], tools: list[ToolSpec], tool_choice: ToolChoice = "auto"
    ) -> LlmReply:
        self.calls.append({"messages": list(messages), "tools": list(tools), "choice": tool_choice})
        step: Step = self.script.pop(0) if self.script else text("Done.")
        if isinstance(step, LlmError):
            raise step
        reply = step if isinstance(step, LlmReply) else step(messages, tools, tool_choice)
        reply.provider, reply.model = self.name, self.model
        return reply
