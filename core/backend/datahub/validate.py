"""Row checks. Every failed check becomes a rejected row with a reason (never a silent fix).

Sales checks: required field missing, date unreadable or in the future, quantity zero,
negative quantity without the refund flag, negative price or discount, unknown branch,
branch the user may not use, duplicate line in the same file. If one line of a bill is
rejected, the other lines of that bill are rejected too, so no half bill is loaded.
"""

import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import pandas as pd

from core.backend.datahub.mapping import FIELDS
from core.backend.datahub.normalize import DateParser, decimal, name_key, text, yes


@dataclass
class Context:
    store_id: uuid.UUID
    branches: dict[str, uuid.UUID]  # branch code -> id, for this store
    allowed_branch_ids: set[uuid.UUID]  # branches this user may load data for
    date_format: str
    timezone: str
    today: date  # in the store's time zone


@dataclass
class RowError:
    row_number: int
    column: str | None
    reason: str
    raw: dict


@dataclass
class Result:
    rows_total: int
    good: list[dict] = field(default_factory=list)
    errors: list[RowError] = field(default_factory=list)
    bad_rows: set[int] = field(default_factory=set)


class _Row:
    """One file row with helpers that record problems instead of raising."""

    def __init__(self, number: int, raw: dict, mapping: dict[str, str], labels: dict[str, str]):
        self.number = number
        self.raw = raw
        self.mapping = mapping
        self.labels = labels
        self.problems: list[tuple[str | None, str]] = []

    def value(self, field_name: str) -> str | None:
        column = self.mapping.get(field_name)
        return text(self.raw.get(column)) if column else None

    def fail(self, field_name: str | None, reason: str) -> None:
        self.problems.append((self.mapping.get(field_name) if field_name else None, reason))

    def required(self, field_name: str) -> str | None:
        value = self.value(field_name)
        if value is None:
            self.fail(field_name, f"{self.labels[field_name]} is missing.")
        return value

    def amount(self, field_name: str, default: Decimal | None = None) -> Decimal | None:
        value = self.value(field_name)
        if value is None:
            return default
        try:
            return decimal(value)
        except ValueError:
            self.fail(field_name, f"{self.labels[field_name]} '{value}' is not a number.")
            return None

    def product(self) -> tuple[str | None, str | None]:
        sku, name = self.value("sku"), self.value("product")
        if sku is None and name is None:
            self.fail("product" if "product" in self.mapping else "sku", "Product is missing.")
        return sku, name


def _product_key(sku: str | None, name: str | None) -> tuple[str, str]:
    return ("sku", sku.upper()) if sku else ("name", name_key(name or ""))


def _rows(frame: pd.DataFrame, mapping: dict[str, str], kind: str):
    labels = {f.name: f.label for f in FIELDS[kind]}
    for index, raw in enumerate(frame.to_dict("records")):
        yield _Row(index + 2, raw, mapping, labels)  # row 1 is the header


def _branch(row: _Row, ctx: Context) -> uuid.UUID | None:
    code = row.required("branch_code")
    if code is None:
        return None
    branch_id = ctx.branches.get(code.upper())
    if branch_id is None:
        row.fail("branch_code", f"Branch code '{code}' is not set up for this store.")
    elif branch_id not in ctx.allowed_branch_ids:
        row.fail("branch_code", f"You do not have access to branch '{code}'.")
    return branch_id


def _reject(result: Result, row: _Row) -> None:
    result.bad_rows.add(row.number)
    for column, reason in row.problems:
        result.errors.append(RowError(row.number, column, reason, row.raw))


def validate_sales(frame: pd.DataFrame, mapping: dict[str, str], ctx: Context) -> Result:
    result = Result(rows_total=len(frame))
    dates = DateParser(ctx.date_format)
    zone = ZoneInfo(ctx.timezone)
    seen: dict[tuple, int] = {}
    bill_rows: dict[tuple, list[dict]] = defaultdict(list)
    bad_bills: dict[tuple, int] = {}

    for row in _rows(frame, mapping, "sales"):
        branch_id = _branch(row, ctx)
        branch_code = (row.value("branch_code") or "").upper()
        bill_no = row.required("bill_no")
        sku, name = row.product()

        sold_at = None
        raw_date = row.required("sold_at")
        if raw_date is not None:
            try:
                local = dates.parse(raw_date)
                if local.date() > ctx.today:
                    row.fail("sold_at", f"Date {raw_date} is in the future.")
                else:
                    sold_at = local.replace(tzinfo=zone)
            except ValueError:
                row.fail("sold_at", f"Date '{raw_date}' cannot be read as {ctx.date_format}.")

        is_refund = yes(row.value("is_refund"))
        qty = row.amount("qty") if row.required("qty") else None
        if qty is not None:
            if qty == 0:
                row.fail("qty", "Quantity is zero.")
            elif qty < 0 and not is_refund:
                row.fail("qty", "Negative quantity is only allowed when the row is a refund.")
        price = row.amount("unit_price") if row.required("unit_price") else None
        if price is not None and price < 0:
            row.fail("unit_price", "Price is negative.")
        discount = row.amount("discount", Decimal(0))
        if discount is not None and discount < 0:
            row.fail("discount", "Discount is negative.")

        bill_key = (branch_code, bill_no)
        if row.problems:
            _reject(result, row)
            if bill_no:
                bad_bills.setdefault(bill_key, row.number)
            continue

        line_key = (branch_code, bill_no, _product_key(sku, name), qty, price, discount, sold_at)
        if line_key in seen:
            row.fail(None, f"Duplicate line: same as row {seen[line_key]}.")
            _reject(result, row)
            continue
        seen[line_key] = row.number

        bill_rows[bill_key].append(
            {
                "row_number": row.number,
                "branch_id": branch_id,
                "bill_no": bill_no,
                "sold_at": sold_at,
                "sku": sku,
                "product": name,
                "category": row.value("category"),
                "qty": qty,
                "unit_price": price,
                "discount": discount,
                "is_refund": is_refund,
                "_raw": row.raw,
            }
        )

    for bill_key, lines in bill_rows.items():
        if bill_key in bad_bills:
            for line in lines:
                result.bad_rows.add(line["row_number"])
                result.errors.append(
                    RowError(
                        line["row_number"],
                        mapping.get("bill_no"),
                        f"Another line of this bill was rejected (row {bad_bills[bill_key]}).",
                        line["_raw"],
                    )
                )
        else:
            result.good.extend(lines)
    return result


def validate_products(frame: pd.DataFrame, mapping: dict[str, str], ctx: Context) -> Result:
    result = Result(rows_total=len(frame))
    seen: dict[tuple, int] = {}
    for row in _rows(frame, mapping, "products"):
        name = row.required("product")
        sku = row.value("sku")
        cost = row.amount("cost_price")
        if cost is not None and cost < 0:
            row.fail("cost_price", "Cost price is negative.")
        if not row.problems:
            key = _product_key(sku, name)
            if key in seen:
                row.fail(None, f"Duplicate product: same as row {seen[key]}.")
            else:
                seen[key] = row.number
        if row.problems:
            _reject(result, row)
            continue
        result.good.append(
            {
                "row_number": row.number,
                "sku": sku,
                "product": name,
                "category": row.value("category"),
                "unit": row.value("unit"),
                "cost_price": cost,
                "_raw": row.raw,
            }
        )
    return result


def validate_stock(frame: pd.DataFrame, mapping: dict[str, str], ctx: Context) -> Result:
    result = Result(rows_total=len(frame))
    dates = DateParser(ctx.date_format)
    seen: dict[tuple, int] = {}
    for row in _rows(frame, mapping, "stock"):
        branch_id = _branch(row, ctx)
        sku, name = row.product()
        qty = row.amount("qty") if row.required("qty") else None
        if qty is not None and qty < 0:
            row.fail("qty", "Stock quantity is negative.")
        as_of = ctx.today
        raw_date = row.value("as_of")
        if raw_date is not None:
            try:
                as_of = dates.parse_date(raw_date)
                if as_of > ctx.today:
                    row.fail("as_of", f"Date {raw_date} is in the future.")
            except ValueError:
                row.fail("as_of", f"Date '{raw_date}' cannot be read as {ctx.date_format}.")
        if not row.problems:
            key = (branch_id, _product_key(sku, name), as_of)
            if key in seen:
                row.fail(None, f"Duplicate stock row: same as row {seen[key]}.")
            else:
                seen[key] = row.number
        if row.problems:
            _reject(result, row)
            continue
        result.good.append(
            {
                "row_number": row.number,
                "branch_id": branch_id,
                "sku": sku,
                "product": name,
                "qty": qty,
                "as_of": as_of,
                "_raw": row.raw,
            }
        )
    return result


VALIDATORS = {"sales": validate_sales, "products": validate_products, "stock": validate_stock}


def local_today(timezone: str) -> date:
    return datetime.now(ZoneInfo(timezone)).date()
