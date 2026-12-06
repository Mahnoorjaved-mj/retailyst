"""LLM adapter and question loop without a database or network (fake transport and provider)."""

import json
from types import SimpleNamespace

import httpx
import pytest

from assistant_app.backend import service
from assistant_app.backend.llm import (
    FakeProvider,
    LlmClient,
    LlmError,
    LlmUnavailable,
    Message,
    ToolCall,
    ToolSpec,
    build_client,
)
from assistant_app.backend.llm.client import BUSY, NOT_SET_UP
from assistant_app.backend.llm.fake import call, text
from assistant_app.backend.llm.gemini import GeminiProvider
from assistant_app.backend.llm.groq import GroqProvider
from assistant_app.backend.registry import ToolResult, compact

SPEC = ToolSpec(
    "sales_summary",
    "Sales for a period.",
    {"type": "object", "properties": {"period": {"type": "string"}}},
)
CONVERSATION = [
    Message("system", "Rules."),
    Message("user", "Sales last week?"),
    Message(
        "assistant",
        None,
        [ToolCall("c1", "sales_summary", {"period": "last_7_days"}, signature="sig-1")],
    ),
    Message(
        "tool",
        json.dumps({"ok": True, "data": {"sales": 1500.5}}),
        tool_call_id="c1",
        name="sales_summary",
    ),
]


def transport(status: int, body: dict, seen: list | None = None) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(request)
        return httpx.Response(status, json=body)

    return httpx.MockTransport(handler)


# ---------- Gemini ----------


def test_gemini_sends_tools_and_reads_a_function_call():
    seen: list[httpx.Request] = []
    reply_body = {
        "candidates": [
            {
                "content": {
                    "role": "model",
                    "parts": [
                        {
                            "functionCall": {"name": "sales_summary", "args": {"period": "today"}},
                            "thoughtSignature": "abc",
                        }
                    ],
                }
            }
        ],
        "usageMetadata": {"promptTokenCount": 120, "candidatesTokenCount": 8},
    }
    provider = GeminiProvider("key-1", "gemini-test", 5, transport(200, reply_body, seen))

    reply = provider.complete(CONVERSATION, [SPEC])

    request = seen[0]
    assert request.headers["x-goog-api-key"] == "key-1"
    assert "key-1" not in str(request.url)
    assert str(request.url).endswith("/models/gemini-test:generateContent")
    body = json.loads(request.content)
    assert body["systemInstruction"]["parts"][0]["text"] == "Rules."
    assert body["tools"][0]["functionDeclarations"][0]["name"] == "sales_summary"
    assert body["toolConfig"]["functionCallingConfig"]["mode"] == "AUTO"
    model_turn = body["contents"][1]
    assert model_turn["role"] == "model"
    assert model_turn["parts"][0]["thoughtSignature"] == "sig-1"
    assert body["contents"][2]["parts"][0]["functionResponse"]["response"]["data"] == {
        "sales": 1500.5
    }
    assert reply.tool_calls[0].name == "sales_summary"
    assert reply.tool_calls[0].args == {"period": "today"}
    assert reply.tool_calls[0].signature == "abc"
    assert (reply.provider, reply.tokens_in, reply.tokens_out) == ("gemini", 120, 8)


def test_gemini_rate_limit_and_timeout_are_errors_we_can_fall_back_from():
    limited = GeminiProvider("k", "m", 5, transport(429, {"error": {}}))
    with pytest.raises(LlmError) as error:
        limited.complete(CONVERSATION, [SPEC])
    assert error.value.kind == "rate_limit" and error.value.can_fall_back

    def slow(request):
        raise httpx.ReadTimeout("slow", request=request)

    timed_out = GeminiProvider("k", "m", 5, httpx.MockTransport(slow))
    with pytest.raises(LlmError) as error:
        timed_out.complete(CONVERSATION, [SPEC])
    assert error.value.kind == "timeout" and error.value.can_fall_back

    bad_key = GeminiProvider("k", "m", 5, transport(400, {"error": "API key not valid"}))
    with pytest.raises(LlmError) as error:
        bad_key.complete(CONVERSATION, [SPEC])
    assert not error.value.can_fall_back


# ---------- Groq ----------


def test_groq_uses_openai_tool_format():
    seen: list[httpx.Request] = []
    reply_body = {
        "model": "llama-test",
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [
                        {
                            "id": "call_9",
                            "type": "function",
                            "function": {
                                "name": "top_products",
                                "arguments": '{"period": "this_month", "limit": 5}',
                            },
                        }
                    ],
                }
            }
        ],
        "usage": {"prompt_tokens": 90, "completion_tokens": 12},
    }
    provider = GroqProvider("gsk-1", "llama-test", 5, transport(200, reply_body, seen))

    reply = provider.complete(CONVERSATION, [SPEC], "none")

    request = seen[0]
    assert request.headers["authorization"] == "Bearer gsk-1"
    body = json.loads(request.content)
    assert body["model"] == "llama-test"
    assert body["tools"][0]["type"] == "function"
    assert body["tool_choice"] == "none"
    assert body["messages"][2]["tool_calls"][0]["function"]["arguments"] == (
        '{"period": "last_7_days"}'
    )
    assert body["messages"][3] == {
        "role": "tool",
        "tool_call_id": "c1",
        "content": '{"ok": true, "data": {"sales": 1500.5}}',
    }
    assert reply.tool_calls[0].args == {"period": "this_month", "limit": 5}
    assert (reply.provider, reply.tokens_in, reply.tokens_out) == ("groq", 90, 12)


# ---------- Fallback and missing keys ----------


def test_fallback_to_the_other_provider_on_429():
    first = FakeProvider([LlmError("rate_limit", "429")], name="gemini")
    second = FakeProvider([text("Sales were 1,500.")], name="groq")
    client = LlmClient([first, second])

    reply = client.complete([Message("user", "hi")], [])

    assert reply.provider == "groq"
    assert reply.text == "Sales were 1,500."
    # The rest of the question stays on the backup provider.
    client.complete([Message("user", "hi")], [])
    assert len(first.calls) == 1 and len(second.calls) == 2


def test_both_providers_fail_gives_the_busy_message():
    client = LlmClient(
        [
            FakeProvider([LlmError("timeout", "slow")], name="gemini"),
            FakeProvider([LlmError("rate_limit", "429")], name="groq"),
        ]
    )
    with pytest.raises(LlmUnavailable) as error:
        client.complete([Message("user", "hi")], [])
    assert (
        str(error.value) == BUSY == "The AI service is busy or not set up. Please try again later."
    )


def test_no_fallback_for_a_bad_request_and_only_one_switch():
    client = LlmClient(
        [FakeProvider([LlmError("error", "bad")]), FakeProvider([text("never used")])]
    )
    with pytest.raises(LlmUnavailable):
        client.complete([Message("user", "hi")], [])


def test_missing_keys_give_a_clear_message_not_a_crash():
    none = SimpleNamespace(
        gemini_api_key=None,
        groq_api_key="",
        gemini_model="g",
        groq_model="q",
        llm_timeout_seconds=30,
        llm_provider="gemini",
    )
    client = build_client(none)
    assert not client.configured
    with pytest.raises(LlmUnavailable) as error:
        client.complete([Message("user", "hi")], [])
    assert str(error.value) == NOT_SET_UP
    assert error.value.reason == "not_configured"


def test_build_client_order_and_single_provider():
    both = SimpleNamespace(
        gemini_api_key="a",
        groq_api_key="b",
        gemini_model="g",
        groq_model="q",
        llm_timeout_seconds=30,
        llm_provider="groq",
    )
    assert [p.name for p in build_client(both).providers] == ["groq", "gemini"]
    assert [p.name for p in build_client(both, only="gemini").providers] == ["gemini"]
    only_groq = SimpleNamespace(**{**vars(both), "gemini_api_key": None, "llm_provider": "gemini"})
    assert [p.name for p in build_client(only_groq).providers] == ["groq"]


# ---------- The loop (fake tools, no database) ----------


@pytest.fixture
def fake_tools(monkeypatch):
    ran: list[dict] = []

    def run_tool(db, user, name, args, offered):
        ran.append({"name": name, "args": args})
        return ToolResult(name, args, True, {"sales": 100.0}, period="last_7_days", branch="BR01")

    monkeypatch.setattr(service, "system_prompt", lambda db, user, today=None: "Rules.")
    monkeypatch.setattr(service, "offered_tools", lambda db, user: [])
    monkeypatch.setattr(service, "run_tool", run_tool)
    return ran


def test_loop_stops_after_five_tool_calls(fake_tools):
    provider = FakeProvider([call("sales_summary", {"period": "today"}) for _ in range(8)])

    result = service.answer(None, None, "Tell me everything", LlmClient([provider]))

    assert len(fake_tools) == 5
    assert len(result.tools) == 5
    # After 5 calls the model is told not to call tools any more.
    assert provider.calls[-1]["choice"] == "none"
    assert result.text == service.NO_ANSWER  # the fake model never wrote an answer


def test_loop_answers_after_a_tool_call(fake_tools):
    provider = FakeProvider(
        [call("sales_summary", {"period": "last_7_days"}), text("Sales were PKR 100.")]
    )

    result = service.answer(None, None, "Sales last week?", LlmClient([provider]))

    assert result.text == "Sales were PKR 100."
    assert service.tools_note(result.tools) == [
        {"tool": "sales_summary", "period": "last_7_days", "branch": "BR01"}
    ]
    tool_message = provider.calls[1]["messages"][-1]
    assert tool_message.role == "tool"
    assert json.loads(tool_message.content) == {"ok": True, "data": {"sales": 100.0}}


def test_many_calls_in_one_reply_are_capped_too(fake_tools):
    many = call("sales_summary")
    many.tool_calls = [ToolCall(f"c{i}", "sales_summary", {}) for i in range(7)]
    provider = FakeProvider([many, text("Done.")])

    service.answer(None, None, "Everything", LlmClient([provider]))

    assert len(fake_tools) == 5
    replies = [m for m in provider.calls[1]["messages"] if m.role == "tool"]
    assert len(replies) == 7  # every call gets a reply; the last 2 say the limit is reached
    assert "limit" in json.loads(replies[-1].content)["error"]


def test_compact_rounds_caps_lists_and_drops_ids():
    data = {"id": "x", "product_id": "y", "value": 1.23456, "rows": list(range(40))}
    assert compact(data) == {"value": 1.23, "rows": list(range(15))}
