"""Google Gemini over REST (generateContent with function declarations).

Docs: https://ai.google.dev/gemini-api/docs/function-calling
The key goes in the x-goog-api-key header, never in the URL (URLs end up in logs).
"""

import json
import uuid
from typing import Any

import httpx

from assistant_app.backend.llm.base import (
    LlmError,
    LlmReply,
    Message,
    ToolCall,
    ToolChoice,
    ToolSpec,
)
from assistant_app.backend.llm.request import post_json

BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"


def _tool_response(content: str | None) -> dict[str, Any]:
    try:
        value = json.loads(content or "null")
    except ValueError:
        value = content
    # functionResponse.response must be an object.
    return value if isinstance(value, dict) else {"result": value}


def to_gemini(
    messages: list[Message], tools: list[ToolSpec], tool_choice: ToolChoice
) -> dict[str, Any]:
    system = [m.content for m in messages if m.role == "system" and m.content]
    contents: list[dict[str, Any]] = []
    for m in messages:
        if m.role == "system":
            continue
        if m.role == "user":
            contents.append({"role": "user", "parts": [{"text": m.content or ""}]})
        elif m.role == "assistant":
            parts: list[dict[str, Any]] = []
            if m.content:
                parts.append({"text": m.content})
            for call in m.tool_calls:
                part: dict[str, Any] = {"functionCall": {"name": call.name, "args": call.args}}
                if call.signature:
                    part["thoughtSignature"] = call.signature
                parts.append(part)
            contents.append({"role": "model", "parts": parts or [{"text": ""}]})
        else:  # tool results of one turn go together in one "user" content
            part = {"functionResponse": {"name": m.name, "response": _tool_response(m.content)}}
            last = contents[-1] if contents else None
            if last and last["role"] == "user" and "functionResponse" in last["parts"][0]:
                last["parts"].append(part)
            else:
                contents.append({"role": "user", "parts": [part]})

    body: dict[str, Any] = {"contents": contents, "generationConfig": {"temperature": 0.2}}
    if system:
        body["systemInstruction"] = {"parts": [{"text": "\n\n".join(system)}]}
    if tools:
        body["tools"] = [
            {
                "functionDeclarations": [
                    {"name": t.name, "description": t.description, "parameters": t.parameters}
                    for t in tools
                ]
            }
        ]
        mode = "NONE" if tool_choice == "none" else "AUTO"
        body["toolConfig"] = {"functionCallingConfig": {"mode": mode}}
    return body


def from_gemini(data: dict[str, Any], model: str) -> LlmReply:
    candidates = data.get("candidates") or []
    if not candidates:
        reason = (data.get("promptFeedback") or {}).get("blockReason", "no answer")
        raise LlmError("error", f"Gemini gave no answer ({reason}).", "gemini")
    parts = (candidates[0].get("content") or {}).get("parts") or []
    texts, calls = [], []
    for part in parts:
        if part.get("thought"):
            continue  # the model's own notes, not part of the answer
        if "functionCall" in part:
            fc = part["functionCall"]
            calls.append(
                ToolCall(
                    id=fc.get("id") or f"call_{uuid.uuid4().hex[:12]}",
                    name=fc.get("name", ""),
                    args=fc.get("args") or {},
                    signature=part.get("thoughtSignature"),
                )
            )
        elif part.get("text"):
            texts.append(part["text"])
    usage = data.get("usageMetadata") or {}
    return LlmReply(
        text="".join(texts).strip() or None,
        tool_calls=calls,
        provider="gemini",
        model=data.get("modelVersion") or model,
        tokens_in=int(usage.get("promptTokenCount") or 0),
        tokens_out=int(usage.get("candidatesTokenCount") or 0)
        + int(usage.get("thoughtsTokenCount") or 0),
    )


class GeminiProvider:
    name = "gemini"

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
            f"{BASE_URL}/{self.model}:generateContent",
            {"x-goog-api-key": self.api_key, "Content-Type": "application/json"},
            to_gemini(messages, tools, tool_choice),
            self.timeout,
            self.transport,
        )
        return from_gemini(data, self.model)
