"""LLM adapter: one interface, three providers (Gemini, Groq, and a fake one for tests).

The model only picks tools and writes the words. Numbers come from our tools.
"""

from assistant_app.backend.llm.base import (
    LlmError,
    LlmReply,
    Message,
    Provider,
    ToolCall,
    ToolSpec,
)
from assistant_app.backend.llm.client import LlmClient, LlmUnavailable, build_client
from assistant_app.backend.llm.fake import FakeProvider

__all__ = [
    "FakeProvider",
    "LlmClient",
    "LlmError",
    "LlmReply",
    "LlmUnavailable",
    "Message",
    "Provider",
    "ToolCall",
    "ToolSpec",
    "build_client",
]
