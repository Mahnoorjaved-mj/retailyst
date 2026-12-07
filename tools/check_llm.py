"""Check the AI Assistant keys: send one short message to Gemini and Groq and print the reply.

Run from the repo root (uses GEMINI_API_KEY, GEMINI_MODEL, GROQ_API_KEY, GROQ_MODEL from .env):
    python tools/check_llm.py                 # both providers that have a key
    python tools/check_llm.py --only gemini   # one provider

For each provider it checks two things:
  1. A plain message gets a reply (the key and the model name work).
  2. Tool calling works: the model asks for our test tool (the AI Assistant needs this).
Only the fixed test text below is sent, never store data. Exit code 0 = every provider with a key
passed, 1 = a provider failed or no key is set.
"""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

HELLO = "Reply with exactly these words: Retailyst check OK"
TOOL_QUESTION = "What were the sales of branch BR01 yesterday? Use the tool."


def check(provider) -> bool:
    from assistant_app.backend.llm.base import LlmError, Message, ToolSpec

    print(f"\n{provider.name} ({provider.model})")
    try:
        reply = provider.complete([Message(role="user", content=HELLO)], [])
        print(f"  1. Plain message: OK, reply: {(reply.text or '').strip()[:80]!r}")
    except LlmError as exc:
        print(f"  1. Plain message: FAILED ({exc.kind}): {exc}")
        return False

    tool = ToolSpec(
        name="sales_summary",
        description="Total sales of one branch on one day.",
        parameters={
            "type": "object",
            "properties": {
                "branch_code": {"type": "string", "description": "Branch code, e.g. BR01"},
                "day": {"type": "string", "description": "yesterday, today or a date"},
            },
            "required": ["branch_code"],
        },
    )
    try:
        reply = provider.complete([Message(role="user", content=TOOL_QUESTION)], [tool])
    except LlmError as exc:
        print(f"  2. Tool calling: FAILED ({exc.kind}): {exc}")
        return False
    if reply.tool_calls:
        call = reply.tool_calls[0]
        print(f"  2. Tool calling: OK, the model asked for {call.name}({call.args})")
        return True
    print("  2. Tool calling: FAILED, the model answered without asking for the tool.")
    print("     Pick a model that supports function calling / tool use (see INTEGRATIONS.md).")
    return False


def main() -> int:
    parser = argparse.ArgumentParser(description="Check the Gemini and Groq keys and models.")
    parser.add_argument("--only", choices=["gemini", "groq"], help="check one provider")
    args = parser.parse_args()

    from assistant_app.backend.llm.gemini import GeminiProvider
    from assistant_app.backend.llm.groq import GroqProvider
    from core.backend.config import settings

    providers = []
    if args.only in (None, "gemini") and settings.gemini_api_key:
        providers.append(
            GeminiProvider(
                settings.gemini_api_key, settings.gemini_model, settings.llm_timeout_seconds
            )
        )
    if args.only in (None, "groq") and settings.groq_api_key:
        providers.append(
            GroqProvider(settings.groq_api_key, settings.groq_model, settings.llm_timeout_seconds)
        )
    if not providers:
        wanted = args.only or "GEMINI_API_KEY or GROQ_API_KEY"
        print(f"No key found for {wanted} in .env. See INTEGRATIONS.md (Gemini / Groq).")
        return 1

    results = {p.name: check(p) for p in providers}
    print()
    for name, ok in results.items():
        print(f"{name:7} {'OK' if ok else 'FAILED'}")
    return 0 if all(results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
