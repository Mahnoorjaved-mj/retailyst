"""The client the assistant uses: the main provider first, the other one as a fallback.

If the provider in use hits a rate limit (429), times out or is down (5xx, no network), the
same call is tried once on the other provider (only if its key is set). The rest of the
question then stays on that provider. If that fails too, LlmUnavailable is raised with a
message for the user.
"""

import logging

from assistant_app.backend.llm.base import (
    LlmError,
    LlmReply,
    Message,
    Provider,
    ToolChoice,
    ToolSpec,
)

log = logging.getLogger(__name__)

NOT_SET_UP = (
    "The AI assistant is not set up yet: there is no Gemini or Groq API key. "
    "Ask your administrator to add one."
)
BUSY = "The AI service is busy or not set up. Please try again later."


class LlmUnavailable(Exception):
    """No provider could answer. The message is shown to the user."""

    def __init__(self, message: str, reason: str) -> None:
        super().__init__(message)
        self.reason = reason  # not_configured or busy


class LlmClient:
    def __init__(self, providers: list[Provider]) -> None:
        self.providers = providers
        self.current = 0
        self.switched = False

    @property
    def configured(self) -> bool:
        return bool(self.providers)

    def complete(
        self, messages: list[Message], tools: list[ToolSpec], tool_choice: ToolChoice = "auto"
    ) -> LlmReply:
        if not self.providers:
            raise LlmUnavailable(NOT_SET_UP, "not_configured")
        provider = self.providers[self.current]
        try:
            return provider.complete(messages, tools, tool_choice)
        except LlmError as exc:
            log.warning("LLM %s failed: %s", provider.name, exc)
            if not exc.can_fall_back or self.switched or len(self.providers) < 2:
                raise LlmUnavailable(BUSY, "busy") from exc
        self.switched = True
        self.current = 1 - self.current
        backup = self.providers[self.current]
        log.info("Trying %s instead.", backup.name)
        try:
            return backup.complete(messages, tools, tool_choice)
        except LlmError as exc:
            log.warning("LLM %s failed too: %s", backup.name, exc)
            raise LlmUnavailable(BUSY, "busy") from exc


def build_client(settings, first: str | None = None, only: str | None = None) -> LlmClient:
    """Providers in order (LLM_PROVIDER first). Providers without a key are left out.
    `only` keeps one provider (the evaluation measures each one alone)."""
    from assistant_app.backend.llm.gemini import GeminiProvider
    from assistant_app.backend.llm.groq import GroqProvider

    timeout = float(settings.llm_timeout_seconds)
    available: dict[str, Provider] = {}
    if settings.gemini_api_key:
        available["gemini"] = GeminiProvider(
            settings.gemini_api_key, settings.gemini_model, timeout
        )
    if settings.groq_api_key:
        available["groq"] = GroqProvider(settings.groq_api_key, settings.groq_model, timeout)
    if only:
        return LlmClient([available[only]] if only in available else [])
    first = (first or settings.llm_provider or "gemini").lower()
    order = [first] + [name for name in ("gemini", "groq") if name != first]
    return LlmClient([available[name] for name in order if name in available])
