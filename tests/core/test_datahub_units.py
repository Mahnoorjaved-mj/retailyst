"""Unit tests for the Data Hub helpers: mapping guess, dates, numbers, names, reader."""

import io
from datetime import datetime
from decimal import Decimal

import pandas as pd
import pytest

from core.backend.datahub.mapping import guess_mapping, mapping_problems
from core.backend.datahub.normalize import DateParser, decimal, name_key, yes
from core.backend.datahub.reader import FileProblem, read_table


def test_guess_mapping_for_common_pos_headers():
    columns = ["Outlet", "Invoice No", "Txn Date", "Item Code", "Item Desc", "Quantity", "Rate"]
    assert guess_mapping(columns, "sales") == {
        "branch_code": "Outlet",
        "bill_no": "Invoice No",
        "sold_at": "Txn Date",
        "sku": "Item Code",
        "product": "Item Desc",
        "qty": "Quantity",
        "unit_price": "Rate",
    }


@pytest.mark.parametrize("header", ["Qty", "Quantity", "Units", "QTY SOLD"])
def test_quantity_synonyms(header):
    assert guess_mapping([header], "sales")["qty"] == header


def test_guess_never_uses_a_column_twice():
    mapping = guess_mapping(["Date", "Branch", "Bill", "Product", "Qty", "Price"], "sales")
    assert len(set(mapping.values())) == len(mapping)


def test_mapping_problems_lists_missing_fields():
    problems = mapping_problems({"branch_code": "Branch"}, "sales", ["Branch"])
    text = " ".join(problems)
    assert "Bill number" in text and "Quantity" in text
    assert "SKU or the product name" in text


def test_mapping_problems_for_a_column_not_in_file():
    problems = mapping_problems({"product": "Name"}, "products", ["Other"])
    assert any("not in the file" in p for p in problems)


@pytest.mark.parametrize(
    ("store_format", "value", "expected"),
    [
        ("DD/MM/YYYY", "05/10/2026", datetime(2026, 10, 5)),  # 5 October (Pakistan)
        ("MM/DD/YYYY", "05/10/2026", datetime(2026, 5, 10)),  # 10 May (US)
        ("DD/MM/YYYY", "5/10/2026 14:30", datetime(2026, 10, 5, 14, 30)),
        ("DD/MM/YYYY", "05/10/2026 02:30 PM", datetime(2026, 10, 5, 14, 30)),
        ("DD-MM-YYYY", "05-10-2026", datetime(2026, 10, 5)),
        ("DD.MM.YYYY", "05.10.2026 09:05:07", datetime(2026, 10, 5, 9, 5, 7)),
        ("DD/MM/YYYY", "2026-10-05 00:00:00", datetime(2026, 10, 5)),  # Excel / ISO
        ("YYYY-MM-DD", "2026-10-05T08:00:00", datetime(2026, 10, 5, 8)),
    ],
)
def test_dates_follow_the_store_format(store_format, value, expected):
    assert DateParser(store_format).parse(value) == expected


@pytest.mark.parametrize("value", ["32/13/2026", "31/02/2026", "yesterday", "2026/13/01"])
def test_unreadable_dates_raise(value):
    with pytest.raises(ValueError):
        DateParser("DD/MM/YYYY").parse(value)


@pytest.mark.parametrize(
    ("value", "expected"),
    [("1,250.50", "1250.50"), ("Rs 1,250", "1250"), ("PKR 99.9", "99.9"), ("-3", "-3")],
)
def test_numbers_with_thousand_separators(value, expected):
    assert decimal(value) == Decimal(expected)


@pytest.mark.parametrize("value", ["abc", "", "1.2.3", "NaN"])
def test_bad_numbers_raise(value):
    with pytest.raises(ValueError):
        decimal(value)


def test_name_key_removes_case_symbols_and_spaces():
    assert name_key("  Lay's   Masala-50g ") == "lay s masala 50g"


def test_refund_flags():
    assert all(yes(v) for v in ["Yes", "y", "TRUE", "1", "Refund", "R"])
    assert not any(yes(v) for v in [None, "", "no", "0", "sale"])


def test_reader_handles_bom_semicolons_and_empty_rows():
    content = "﻿Branch;Qty\nBR01;2\n;\nBR02;3\n".encode()
    frame = read_table(content, "sales.csv")
    assert list(frame.columns) == ["Branch", "Qty"]
    assert frame.to_dict("records") == [
        {"Branch": "BR01", "Qty": "2"},
        {"Branch": "BR02", "Qty": "3"},
    ]


def test_reader_handles_windows_1252():
    frame = read_table("Product\nCafé Latte\n".encode("cp1252"), "products.csv")
    assert frame.iloc[0]["Product"] == "Café Latte"


def test_reader_reads_excel():
    buffer = io.BytesIO()
    pd.DataFrame({"SKU": ["A1"], "Product Name": ["Tea"], "Cost Price": [12.5]}).to_excel(
        buffer, index=False
    )
    frame = read_table(buffer.getvalue(), "products.xlsx")
    assert frame.to_dict("records") == [{"SKU": "A1", "Product Name": "Tea", "Cost Price": "12.5"}]


@pytest.mark.parametrize(("content", "name"), [(b"a,b\n1,2\n", "data.pdf"), (b"   ", "x.csv")])
def test_reader_rejects_wrong_type_and_empty_file(content, name):
    with pytest.raises(FileProblem):
        read_table(content, name)
