"""The fixed list of read-only data tools the model may ask for.

- Each tool belongs to an app and a feature. A tool is offered only when that app and feature
  are on for the store and the user may open the app (core.backend.access). Sales tools are
  core data: they are offered to every user of the assistant.
- Every tool also checks access itself, so a tool the model "invents" or a branch the user may
  not see still fails with AccessDenied.
- Other apps' modules are imported only when used. If a module is missing or broken, its
  tools are not offered and the assistant still works.
- Results are made small (rounded numbers, short lists) before they go to the model.
"""

import importlib
import logging
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from assistant_app.backend.llm import ToolSpec
from assistant_app.backend.resolve import (
    FoundBranch,
    ToolInputError,
    resolve_branch,
    resolve_product,
)
from core.backend.access import AccessDenied, openable_apps, store_feature_switches
from core.backend.models import User

log = logging.getLogger(__name__)

PERIODS = ["today", "yesterday", "last_7_days", "last_30_days", "this_month"]
MAX_LIST = 15  # items per list sent to the model
MAX_LIMIT = 20
MAX_TEXT = 200

# ---------- JSON schema pieces ----------

PERIOD = {
    "type": "string",
    "enum": PERIODS,
    "description": "Time period. 'last week' means last_7_days; 'last month' means last_30_days.",
}
BRANCH = {
    "type": "string",
    "description": "Branch code (like BR01) or name. Leave out for all branches.",
}
PRODUCT = {"type": "string", "description": "Product name as the user wrote it, or its SKU."}
LIMIT = {"type": "integer", "description": f"How many rows to return (1-{MAX_LIMIT})."}


def schema(required: tuple[str, ...] = (), **properties: dict) -> dict[str, Any]:
    out: dict[str, Any] = {"type": "object", "properties": properties}
    if required:
        out["required"] = list(required)
    return out


@dataclass
class Args:
    """Arguments after checks: names turned into IDs, numbers capped."""

    raw: dict[str, Any]
    branch: FoundBranch | None = None
    product_id: str | None = None
    product_name: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def branch_id(self) -> uuid.UUID | None:
        return self.branch.id if self.branch else None

    def limit(self, default: int = 10) -> int:
        return _int(self.raw.get("limit"), default, 1, MAX_LIMIT)

    def period(self) -> str:
        value = str(self.raw.get("period") or "last_7_days")
        if value not in PERIODS:
            raise ToolInputError(f"Unknown period '{value}'. Use one of: {', '.join(PERIODS)}.")
        return value


def _int(value: Any, default: int, low: int, high: int) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        number = default
    return min(max(number, low), high)


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    parameters: dict[str, Any]
    app: str | None  # None = core data (sales)
    feature: str | None
    module: str
    function: str
    call: Callable[[Callable, Session, User, Args], Any]
    period: Callable[[Args], str]
    uses_branch: bool = False
    uses_product: bool = False

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(self.name, self.description, self.parameters)

    def load(self) -> Callable | None:
        try:
            return getattr(importlib.import_module(self.module), self.function)
        except Exception as exc:  # missing or half-written module: do not offer the tool
            log.warning("Tool %s not available: %s", self.name, exc)
            return None


def _latest(_: Args) -> str:
    return "latest analysis"


TOOLS: list[Tool] = [
    Tool(
        "sales_summary",
        "Total sales, number of bills and average bill for a period, compared with the "
        "period before. Refund bills are not counted as sales; their value is in 'refunds'.",
        schema(period=PERIOD, branch=BRANCH),
        None,
        None,
        "core.backend.sales_tools",
        "sales_summary",
        lambda f, db, user, a: f(db, user, period=a.period(), branch_id=a.branch_id),
        lambda a: a.period(),
        uses_branch=True,
    ),
    Tool(
        "top_products",
        "Best-selling products of a period by sales value, with quantity sold.",
        schema(period=PERIOD, branch=BRANCH, limit=LIMIT),
        None,
        None,
        "core.backend.sales_tools",
        "top_products",
        lambda f, db, user, a: f(
            db, user, period=a.period(), branch_id=a.branch_id, limit=a.limit()
        ),
        lambda a: a.period(),
        uses_branch=True,
    ),
    Tool(
        "bought_together",
        "Products customers usually buy together with one product (from the latest "
        "Assortment analysis).",
        schema(("product",), product=PRODUCT, branch=BRANCH, limit=LIMIT),
        "assortment",
        "assortment.recommendations",
        "assortment_app.backend.tools",
        "bought_together",
        lambda f, db, user, a: f(db, user, a.product_id, branch_id=a.branch_id, limit=a.limit(5)),
        _latest,
        uses_branch=True,
        uses_product=True,
    ),
    Tool(
        "top_pairs",
        "The strongest pairs of products bought in the same bill.",
        schema(branch=BRANCH, limit=LIMIT),
        "assortment",
        "assortment.bought_together",
        "assortment_app.backend.tools",
        "top_pairs",
        lambda f, db, user, a: f(db, user, branch_id=a.branch_id, limit=a.limit()),
        _latest,
        uses_branch=True,
    ),
    Tool(
        "top_bundles",
        "Groups of 2 or 3 products often bought together (bundle ideas).",
        schema(limit=LIMIT),
        "assortment",
        "assortment.bundles",
        "assortment_app.backend.tools",
        "top_bundles",
        lambda f, db, user, a: f(db, user, limit=a.limit(5)),
        _latest,
    ),
    Tool(
        "product_forecast",
        "Expected sales (units) of one product for the next 7, 14 or 30 days.",
        schema(
            ("product",),
            product=PRODUCT,
            branch=BRANCH,
            days={"type": "integer", "enum": [7, 14, 30], "description": "Days ahead."},
        ),
        "stock",
        "stock.forecast",
        "stock_app.backend.tools",
        "product_forecast",
        lambda f, db, user, a: f(db, user, a.product_id, a.branch_id, days=a.extra["days"]),
        lambda a: f"next {a.extra['days']} days",
        uses_branch=True,
        uses_product=True,
    ),
    Tool(
        "reorder_list",
        "Products to order now, most urgent first, with the quantity to order.",
        schema(branch=BRANCH, limit=LIMIT),
        "stock",
        "stock.reorder_list",
        "stock_app.backend.tools",
        "reorder_list",
        lambda f, db, user, a: f(db, user, branch_id=a.branch_id, limit=a.limit()),
        _latest,
        uses_branch=True,
    ),
    Tool(
        "stock_out_soon",
        "Products that will run out before the next delivery arrives.",
        schema(branch=BRANCH),
        "stock",
        "stock.stockout_alerts",
        "stock_app.backend.tools",
        "stock_out_soon",
        lambda f, db, user, a: f(db, user, branch_id=a.branch_id),
        _latest,
        uses_branch=True,
    ),
    Tool(
        "dead_stock",
        "Products that have stock but no sales for 60 days, most money stuck first.",
        schema(branch=BRANCH, limit=LIMIT),
        "stock",
        "stock.dead_stock",
        "stock_app.backend.tools",
        "dead_stock",
        lambda f, db, user, a: f(db, user, branch_id=a.branch_id, limit=a.limit()),
        _latest,
        uses_branch=True,
    ),
    Tool(
        "margins",
        "Profit margin per product over the last 90 days of sales, lowest margin first. "
        "For the whole store (not per branch).",
        schema(
            category={"type": "string", "description": "Optional product category."},
            limit=LIMIT,
        ),
        "pricing",
        "pricing.margin_view",
        "pricing_app.backend.tools",
        "margins",
        lambda f, db, user, a: f(
            db, user, category=(a.raw.get("category") or None), limit=a.limit()
        ),
        lambda a: "last 90 days",
    ),
    Tool(
        "low_margin_products",
        "Products below the owner's minimum margin or sold below cost, lowest first.",
        schema(limit=LIMIT),
        "pricing",
        "pricing.margin_view",
        "pricing_app.backend.tools",
        "low_margin_products",
        lambda f, db, user, a: f(db, user, limit=a.limit()),
        lambda a: "last 90 days",
    ),
    Tool(
        "price_suggestions",
        "Price changes waiting for the owner's decision, biggest expected profit gain first.",
        schema(limit=LIMIT),
        "pricing",
        "pricing.suggestions",
        "pricing_app.backend.tools",
        "price_suggestions",
        lambda f, db, user, a: f(db, user, limit=a.limit()),
        _latest,
    ),
    Tool(
        "cost_increases",
        "Products whose cost went up recently (open alerts).",
        schema(days={"type": "integer", "description": "Look back this many days (1-365)."}),
        "pricing",
        "pricing.cost_alerts",
        "pricing_app.backend.tools",
        "cost_increases",
        lambda f, db, user, a: f(db, user, days=a.extra["days"]),
        lambda a: f"last {a.extra['days']} days",
    ),
]

BY_NAME = {tool.name: tool for tool in TOOLS}


def offered_tools(db: Session, user: User) -> list[Tool]:
    """Tools for this user: app and feature on for the store, app given to the user, module
    loads. Without access to the assistant itself, nothing is offered."""
    if user.store_id is None:
        return []
    apps = set(openable_apps(db, user))
    if "assistant" not in apps:
        return []
    features = store_feature_switches(db, user.store_id)
    if not features.get("assistant.chat"):
        return []
    return [
        tool
        for tool in TOOLS
        if (tool.app is None or tool.app in apps)
        and (tool.feature is None or features.get(tool.feature, False))
        and tool.load() is not None
    ]


# ---------- Running a tool ----------


@dataclass
class ToolResult:
    name: str
    args: dict[str, Any]
    ok: bool
    data: Any = None
    error: str | None = None
    ms: int = 0
    period: str | None = None
    branch: str | None = None

    def for_model(self) -> dict[str, Any]:
        if self.ok:
            empty = self.data in (None, [], {}) or (
                isinstance(self.data, dict) and self.data.get("items") == []
            )
            out = {"ok": True, "data": self.data}
            if empty:
                out["note"] = "No data found. Tell the user you don't have that data."
            return out
        return {"ok": False, "error": self.error}

    def log_row(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "args": self.args,
            "ok": self.ok,
            "ms": self.ms,
            "period": self.period,
            "branch": self.branch,
            "error": self.error,
        }


def _prepare(tool: Tool, db: Session, user: User, raw: dict[str, Any]) -> Args:
    args = Args(raw=raw)
    if tool.uses_branch:
        args.branch = resolve_branch(db, user, raw.get("branch"))
    if tool.uses_product:
        product = resolve_product(db, user, raw.get("product"))
        args.product_id, args.product_name = str(product.id), product.name
    if tool.name == "product_forecast":
        days = _int(raw.get("days"), 7, 1, 30)
        args.extra["days"] = min((7, 14, 30), key=lambda d: abs(d - days))
    if tool.name == "cost_increases":
        args.extra["days"] = _int(raw.get("days"), 30, 1, 365)
    return args


def run_tool(db: Session, user: User, name: str, raw: dict[str, Any], offered: list[Tool]):
    """Run one tool for the model. Never raises: errors go back to the model as text."""
    started = time.perf_counter()
    raw = dict(raw or {})
    result = ToolResult(name=name, args=raw, ok=False)
    tool = next((t for t in offered if t.name == name), None)
    try:
        if tool is None:
            raise ToolInputError(f"There is no tool '{name}' for this user.")
        args = _prepare(tool, db, user, raw)
        result.period = tool.period(args)
        result.branch = args.branch.label if args.branch else None
        function = tool.load()
        if function is None:
            raise ToolInputError("This data is not available right now.")
        data = tool.call(function, db, user, args)
        if isinstance(data, dict) and data.get("branch") and not result.branch:
            result.branch = str(data["branch"])
        if args.product_name:
            data = {"product": args.product_name, "result": data}
        result.data = compact(data)
        result.ok = True
    except (AccessDenied, ToolInputError) as exc:
        result.error = str(exc)
    except Exception as exc:  # a bug or a missing table in another app: tell the model, log it
        log.exception("Tool %s failed", name)
        db.rollback()
        result.error = f"This data is not available right now ({type(exc).__name__})."
    if result.ok and result.branch is None and tool:
        result.branch = "All your branches" if tool.uses_branch else "Whole store"
    result.ms = int((time.perf_counter() - started) * 1000)
    return result


def compact(value: Any, depth: int = 0) -> Any:
    """Small, JSON-safe copy: rounded numbers, short lists and texts."""
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, float):
        return round(value, 2)
    if isinstance(value, Decimal):
        return round(float(value), 2)
    if isinstance(value, int | str):
        return value[:MAX_TEXT] if isinstance(value, str) else value
    if isinstance(value, datetime | date):
        return value.isoformat()
    if isinstance(value, uuid.UUID):
        return None  # IDs mean nothing to the user; leave them out
    if depth > 4:
        return str(value)[:MAX_TEXT]
    if isinstance(value, dict):
        return {
            str(k): compact(v, depth + 1)
            for k, v in value.items()
            if not (str(k).endswith("_id") or str(k) == "id")
        }
    if isinstance(value, list | tuple | set):
        return [compact(v, depth + 1) for v in list(value)[:MAX_LIST]]
    return str(value)[:MAX_TEXT]
