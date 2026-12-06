"""AI Assistant with the database: sales tools, tools offered, branch rules, API, limits.

The model is a FakeProvider (no network). Neon is slow, so each test checks several things.
"""

import json
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from assistant_app.backend.llm import LlmClient, build_client
from assistant_app.backend.llm.client import NOT_SET_UP
from assistant_app.backend.llm.fake import call, text
from assistant_app.backend.models import AssistantMessage, AssistantSetting
from assistant_app.backend.registry import TOOLS, offered_tools, run_tool
from assistant_app.backend.resolve import ToolInputError, resolve_branch, resolve_product
from assistant_app.backend.router import get_llm_client
from core.backend import sales_tools
from core.backend.access import AccessDenied
from core.backend.main import app
from core.backend.models import StoreApp, StoreFeature, UserAppAccess
from tests.helpers import login_headers

BASE = "/api/v1/assistant"


def names(tools) -> set[str]:
    return {t.name for t in tools}


def test_sales_tools_numbers_branches_and_isolation(db, chat_store):
    owner, staff = chat_store["owner"], chat_store["staff"]

    week = sales_tools.sales_summary(db, owner, "last_7_days")
    assert week["branch"] == "All branches"
    assert (week["sales"], week["bills"], week["average_bill"]) == (580.0, 3, 193.33)
    assert (week["refunds"], week["net_sales"]) == (100.0, 480.0)
    assert week["previous_period"]["sales"] == 200.0
    assert week["previous_period"]["bills"] == 1
    assert week["change_pct"]["sales"] == 190.0

    yesterday = sales_tools.sales_summary(db, owner, "yesterday")
    assert yesterday["sales"] == 580.0
    assert yesterday["change_pct"]["sales"] is None  # nothing the day before

    only_br02 = sales_tools.sales_summary(db, owner, "last_7_days", chat_store["br02"].id)
    assert (only_br02["sales"], only_br02["branch"]) == (240.0, "DHA (BR02)")

    top = sales_tools.top_products(db, owner, "last_7_days")
    assert [(i["product"], i["quantity"], i["sales"]) for i in top["items"]] == [
        ("Tea", 3.0, 290.0),
        ("Milk", 3.0, 240.0),
        ("Sugar", 1.0, 50.0),
    ]

    # Staff with BR01 only: their branch only, and BR02 is refused.
    mine = sales_tools.sales_summary(db, staff, "last_7_days")
    assert (mine["sales"], mine["bills"]) == (340.0, 2)
    assert mine["branch"] == "Your branches: Gulshan (BR01)"
    with pytest.raises(AccessDenied):
        sales_tools.sales_summary(db, staff, "last_7_days", chat_store["br02"].id)
    with pytest.raises(AccessDenied):
        resolve_branch(db, staff, "DHA")
    assert resolve_branch(db, staff, "br01").code == "BR01"

    # Another store: its branch id is refused, its products are never found.
    other_branch = chat_store["other_branch"]
    with pytest.raises(AccessDenied):
        sales_tools.sales_summary(db, owner, "last_7_days", other_branch.id)
    assert resolve_product(db, owner, "tea").id == chat_store["products"]["Tea"].id
    with pytest.raises(ToolInputError):
        resolve_product(db, owner, "Rare Saffron")
    assert all(i["product"] != "Rare Saffron" for i in top["items"])


def test_tools_offered_follow_switches_and_access(db, chat_store):
    owner, staff, store = chat_store["owner"], chat_store["staff"], chat_store["store"]
    loadable = {t.name for t in TOOLS if t.load() is not None}
    sales = {"sales_summary", "top_products"}

    assert names(offered_tools(db, owner)) == loadable
    # Staff has only the assistant app: only the core sales tools.
    assert names(offered_tools(db, staff)) == sales

    db.add(UserAppAccess(user_id=staff.id, app_key="stock"))
    db.add(StoreFeature(store_id=store.id, feature_key="stock.dead_stock", enabled=False))
    db.add(StoreFeature(store_id=store.id, feature_key="pricing.margin_view", enabled=False))
    db.add(StoreApp(store_id=store.id, app_key="assortment", enabled=False))
    db.commit()

    stock = {"product_forecast", "reorder_list", "stock_out_soon"} & loadable
    assert names(offered_tools(db, staff)) == sales | stock
    owner_tools = names(offered_tools(db, owner))
    assert not owner_tools & {"dead_stock", "margins", "low_margin_products"}
    assert not owner_tools & {"bought_together", "top_pairs", "top_bundles"}

    # A tool that is not offered cannot be run, even if the model asks for it.
    result = run_tool(db, staff, "margins", {}, offered_tools(db, staff))
    assert not result.ok and "no tool" in result.error

    db.add(StoreFeature(store_id=store.id, feature_key="assistant.chat", enabled=False))
    db.commit()
    assert offered_tools(db, owner) == []


def test_staff_cannot_get_another_branch_through_the_model(client, chat_store, fake_llm):
    staff = login_headers(client, "gulshan@chat.pk")
    provider = fake_llm(
        call("sales_summary", {"period": "last_7_days", "branch": "BR02"}),
        call("sales_summary", {"period": "last_7_days"}, call_id="c2"),
        text("Gulshan (BR01) sold PKR 340 in the last 7 days."),
    )

    response = client.post(f"{BASE}/ask", json={"question": "Sales in DHA?"}, headers=staff)

    assert response.status_code == 200, response.text
    body = response.json()
    tool_replies = [m for m in provider.calls[-1]["messages"] if m.role == "tool"]
    refused, allowed = (json.loads(m.content) for m in tool_replies)
    assert refused == {"ok": False, "error": "You do not have access to this branch."}
    assert allowed["data"]["sales"] == 340.0 and allowed["data"]["bills"] == 2
    assert body["tools_used"] == [
        {
            "tool": "sales_summary",
            "period": "last_7_days",
            "branch": "Your branches: Gulshan (BR01)",
        }
    ]
    # The model is only offered the tools the staff user may use.
    assert {t.name for t in provider.calls[0]["tools"]} == {"sales_summary", "top_products"}
    system = provider.calls[0]["messages"][0].content
    assert "BR01 Gulshan" in system and "BR02" not in system


def test_ask_history_usage_and_suggestions(client, db, chat_store, fake_llm):
    owner = login_headers(client, "owner@chat.pk")
    staff = login_headers(client, "gulshan@chat.pk")
    fake_llm(call("top_products", {"period": "last_7_days", "limit": 3}), text("Tea sold most."))

    first = client.post(f"{BASE}/ask", json={"question": "Top products?"}, headers=owner).json()
    assert first["answer"] == "Tea sold most."
    assert first["provider"] == "fake"
    assert first["remaining_this_month"] == 299
    conversation = first["conversation_id"]

    fake_llm(text("Follow-up answer."))
    second = client.post(
        f"{BASE}/ask",
        json={"question": "And Sugar?", "conversation_id": conversation},
        headers=owner,
    ).json()
    assert second["conversation_id"] == conversation

    fake_llm(text("Staff answer."))
    client.post(f"{BASE}/ask", json={"question": "Staff question"}, headers=staff)

    saved = db.scalars(
        select(AssistantMessage).where(AssistantMessage.conversation_id == conversation)
    ).all()
    assert len(saved) == 2
    row = next(r for r in saved if r.question == "Top products?")
    assert row.status == "ok" and row.tools_used[0]["name"] == "top_products"
    assert row.tools_used[0]["args"] == {"period": "last_7_days", "limit": 3}
    assert row.tools_used[0]["ok"] is True and row.tokens_in == 10

    history = client.get(f"{BASE}/history", headers=owner).json()
    assert [m["question"] for m in history["messages"]] == ["Top products?", "And Sugar?"]
    assert history["messages"][0]["tools_used"][0]["tool"] == "top_products"
    # The staff user never sees the owner's chat, even with its id.
    other = client.get(
        f"{BASE}/history", params={"conversation_id": conversation}, headers=staff
    ).json()
    assert other["messages"] == []
    fake_llm(text("never"))
    stolen = client.post(
        f"{BASE}/ask", json={"question": "hi", "conversation_id": conversation}, headers=staff
    )
    assert stolen.status_code == 404

    usage = client.get(f"{BASE}/usage", headers=owner).json()
    assert (usage["used"], usage["limit"], usage["remaining"]) == (3, 300, 297)
    assert usage["configured"] is True

    staff_questions = client.get(f"{BASE}/suggested-questions", headers=staff).json()
    assert "What were my sales last week?" in staff_questions
    assert not any("reorder" in q or "margin" in q for q in staff_questions)


def test_monthly_limit_returns_429(client, db, chat_store, fake_llm):
    db.add(AssistantSetting(store_id=chat_store["store"].id, monthly_questions=1))
    db.commit()
    owner = login_headers(client, "owner@chat.pk")
    fake_llm(text("One."), text("Two."))

    assert client.post(f"{BASE}/ask", json={"question": "a"}, headers=owner).status_code == 200
    blocked = client.post(f"{BASE}/ask", json={"question": "b"}, headers=owner)

    assert blocked.status_code == 429
    assert "used all 1 AI Assistant questions" in blocked.json()["detail"]
    statuses = db.scalars(select(AssistantMessage.status).order_by(AssistantMessage.created_at))
    assert list(statuses) == ["ok", "limit"]


def test_feature_off_missing_keys_and_both_busy(client, db, chat_store, fake_llm):
    owner = login_headers(client, "owner@chat.pk")

    # No keys: a clear message, saved as an error, not a crash.
    no_keys = SimpleNamespace(
        gemini_api_key=None,
        groq_api_key=None,
        gemini_model="g",
        groq_model="q",
        llm_timeout_seconds=1,
        llm_provider="gemini",
    )
    app.dependency_overrides[get_llm_client] = lambda: build_client(no_keys)
    response = client.post(f"{BASE}/ask", json={"question": "Sales?"}, headers=owner)
    assert response.status_code == 503
    assert response.json()["detail"] == NOT_SET_UP
    assert client.get(f"{BASE}/usage", headers=owner).json()["configured"] is False
    row = db.scalar(select(AssistantMessage))
    assert (row.status, row.answer) == ("error", None)

    # Both providers busy.
    from assistant_app.backend.llm import FakeProvider, LlmError

    app.dependency_overrides[get_llm_client] = lambda: LlmClient(
        [
            FakeProvider([LlmError("rate_limit", "429")], name="gemini"),
            FakeProvider([LlmError("timeout", "slow")], name="groq"),
        ]
    )
    busy = client.post(f"{BASE}/ask", json={"question": "Sales?"}, headers=owner)
    assert busy.status_code == 503
    assert busy.json()["detail"] == "The AI service is busy or not set up. Please try again later."

    # Chat switched off: 403 on the chat routes; /ping still works while the app is on.
    db.add(
        StoreFeature(store_id=chat_store["store"].id, feature_key="assistant.chat", enabled=False)
    )
    db.commit()
    fake_llm(text("never"))
    off = client.post(f"{BASE}/ask", json={"question": "Sales?"}, headers=owner)
    assert off.status_code == 403
    assert "turned off" in off.json()["detail"]
    assert client.get(f"{BASE}/suggested-questions", headers=owner).status_code == 403
    assert client.get(f"{BASE}/ping", headers=owner).status_code == 200
