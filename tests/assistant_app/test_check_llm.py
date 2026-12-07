"""tools/check_llm.py: a provider passes only when it answers and asks for the test tool."""

import importlib.util
from pathlib import Path

from assistant_app.backend.llm.base import LlmError
from assistant_app.backend.llm.fake import FakeProvider, call, text

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("check_llm", ROOT / "tools" / "check_llm.py")
check_llm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_llm)


def test_provider_that_answers_and_calls_the_tool_passes():
    provider = FakeProvider(
        [text("Retailyst check OK"), call("sales_summary", {"branch_code": "BR01"})]
    )

    assert check_llm.check(provider) is True
    assert provider.calls[0]["tools"] == []  # first a plain message
    assert provider.calls[1]["tools"][0].name == "sales_summary"


def test_model_without_tool_calling_fails():
    provider = FakeProvider([text("Retailyst check OK"), text("Sales were high.")])

    assert check_llm.check(provider) is False


def test_bad_key_fails():
    provider = FakeProvider([LlmError("error", "API key not valid", "fake")])

    assert check_llm.check(provider) is False
