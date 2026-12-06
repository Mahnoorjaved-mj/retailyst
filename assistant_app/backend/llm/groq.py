"""Groq over its OpenAI-compatible chat completions API with tools.

Docs: https://console.groq.com/docs/tool-use
"""

import json
from typing import Any

import httpx

from assistant_app.backend.llm.base import LlmReply, Message, ToolCall, ToolChoice, ToolSpec
from assistant_app.backend.llm.request import post_json

URL = "https://api.groq.com/openai/v1/chat/completions"


def to_openai(
    messages: list[Message], tools: list[ToolSpec], tool_choice: ToolChoice, model: str
) -> dict[str, Any]:
    out: list[dict[str, Any]] = []
    for m in messages:
        if m.role in ("system", "user"):
            out.append({"role": m.role, "content": m.content or ""})
        elif m.role == "assistant":
            item: dict[str, Any] = {"role": "assistant", "content": m.content}
            if m.tool_calls:
                item["tool_calls"] = [
                    {
                        "id": c.id,
                        "type": "function",
                        "function": {"name": c.name, "arguments": json.dumps(c.args)},
                    }
                    for c in m.tool_calls
                ]
            out.append(item)
        else:
            out.append({"role": "tool", "tool_call_id": m.tool_call_id, "content": m.content or ""})

    body: dict[str, Any] = {"model": model, "messages": out, "temperature": 0.2}
    if tools:
        body["tools"] = [
            {
                "type": "function",
                "function": {
                    "name": t.name,
                    "description": t.description,
                    "parameters": t.parameters,
                },
            }
            for t in tools
        ]
        body["tool_choice"] = tool_choice
    return body


def _args(raw: str | dict | None) -> dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    try:
        value = json.loads(raw or "{}")
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}


def from_openai(data: dict[str, Any], provider: str, model: str) -> LlmReply:
    message = ((data.get("choices") or [{}])[0]).get("message") or {}
    calls = [
        ToolCall(
            id=c.get("id") or f"call_{i}",
            name=(c.get("function") or {}).get("name", ""),
            args=_args((c.get("function") or {}).get("arguments")),
        )
        for i, c in enumerate(message.get("tool_calls") or [])
    ]
    usage = data.get("usage") or {}
    return LlmReply(
        text=(message.get("content") or "").strip() or None,
        tool_calls=calls,
        provider=provider,
        model=data.get("model") or model,
        tokens_in=int(usage.get("prompt_tokens") or 0),
        tokens_out=int(usage.get("completion_tokens") or 0),
    )


class GroqProvider:
    name = "groq"

    def __init__(
        self,
        api_key: str,
        model: str,
        timeout: float = 30,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        self.transport = transport

    def complete(
        self, messages: list[Message], tools: list[ToolSpec], tool_choice: ToolChoice = "auto"
    ) -> LlmReply:
        data = post_json(
            self.name,
            URL,
            {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
            to_openai(messages, tools, tool_choice, self.model),
            self.timeout,
            self.transport,
        )
        return from_openai(data, self.name, self.model)
