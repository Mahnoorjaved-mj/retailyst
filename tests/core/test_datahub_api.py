"""Data Hub API: uploads, checks, report, duplicates, delete, matching, readiness, isolation."""

import csv
import io
import json
from pathlib import Path

import pytest
from sqlalchemy import func, select

from core.backend.datahub import limits, service
from core.backend.datahub.models import Bill, BillLine, Product, ProductMatchSuggestion, StockLevel
from core.backend.models import Role, UserPermission
from tests.helpers import login_headers

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "datahub"


@pytest.fixture
def shop(db, make_store, make_branch, make_user):
    """Store with branches BR01 and BR02 and a logged-in store admin."""
    store = make_store("Demo Mart")
    make_branch(store, "BR01")
    make_branch(store, "BR02")
    make_user("owner@example.com", Role.STORE_ADMIN, store)
    return store


@pytest.fixture
def headers(client, shop):
    return login_headers(client, "owner@example.com")


def upload(client, headers, kind, name, content=None, mapping=None):
    content = content if content is not None else (FIXTURES / name).read_bytes()
    data = {"kind": kind}
    if mapping is not None:
        data["mapping"] = json.dumps(mapping)
    response = client.post(
        "/api/v1/data/uploads", data=data, files={"file": (name, content)}, headers=headers
    )
    assert response.status_code == 202, response.text
    # TestClient runs background tasks before returning, so the upload is finished.
    report = client.get(f"/api/v1/data/uploads/{response.json()['id']}", headers=headers)
    return report.json()


def errors_csv(client, headers, upload_id) -> list[dict]:
    text = client.get(f"/api/v1/data/uploads/{upload_id}/errors.csv", headers=headers).text
    return list(csv.DictReader(io.StringIO(text.lstrip("﻿"))))


def count(db, model, *where) -> int:
    return db.scalar(select(func.count()).select_from(model).where(*where))


# ---------- Preview and mapping ----------


def test_preview_guesses_mapping_and_returns_sample(client, headers):
    response = client.post(
        "/api/v1/data/uploads/preview",
        data={"kind": "sales"},
        files={"file": ("sales.csv", (FIXTURES / "sales_good.csv").read_bytes())},
        headers=headers,
    )
    body = response.json()
    assert response.status_code == 200
    assert body["columns"][0] == "Branch"  # BOM removed
    assert body["guessed_mapping"]["qty"] == "Qty"
    assert body["guessed_mapping"]["product"] == "Item Desc"
    assert len(body["sample_rows"]) == 4
    assert body["problems"] == [] and body["saved_mapping"] is None


def test_saved_mapping_is_returned_next_time(client, headers):
    mapping = {"product": "Product Name", "sku": "SKU", "cost_price": "Cost Price"}
    assert (
        client.put(
            "/api/v1/data/mappings/products", json={"mapping": mapping}, headers=headers
        ).status_code
        == 200
    )
    preview = client.post(
        "/api/v1/data/uploads/preview",
        data={"kind": "products"},
        files={"file": ("p.csv", (FIXTURES / "products.csv").read_bytes())},
        headers=headers,
    ).json()
    assert preview["saved_mapping"] == mapping


def test_mapping_without_required_field_is_rejected(client, headers):
    response = client.put(
        "/api/v1/data/mappings/sales", json={"mapping": {"qty": "Qty"}}, headers=headers
    )
    assert response.status_code == 422


def test_wrong_file_type_and_too_large_file(client, headers, monkeypatch):
    wrong = client.post(
        "/api/v1/data/uploads",
        data={"kind": "sales"},
        files={"file": ("sales.pdf", b"x")},
        headers=headers,
    )
    assert wrong.status_code == 400

    monkeypatch.setattr("core.backend.routers.data.MAX_FILE_BYTES", 10)
    big = client.post(
        "/api/v1/data/uploads",
        data={"kind": "sales"},
        files={"file": ("sales.csv", b"Branch,Qty\nBR01,1\nBR01,2\n")},
        headers=headers,
    )
    assert big.status_code == 400
    assert "larger than" in big.json()["detail"]


def test_too_many_rows_fails_the_upload(client, headers, monkeypatch):
    monkeypatch.setattr(service, "MAX_ROWS", 2)
    report = upload(client, headers, "sales", "sales_good.csv")
    assert report["status"] == "failed"
    assert "limit is 2 rows" in report["message"]


# ---------- Sales checks ----------


def test_good_sales_file_loads_bills_lines_and_products(client, db, headers, shop):
    report = upload(client, headers, "sales", "sales_good.csv")

    assert report["status"] == "done"
    assert (report["rows_total"], report["rows_ok"], report["rows_bad"]) == (4, 4, 0)
    assert count(db, Bill, Bill.store_id == shop.id) == 3
    assert count(db, BillLine, BillLine.store_id == shop.id) == 4
    assert count(db, Product, Product.store_id == shop.id) == 3  # created from sales rows
    bill = db.scalar(select(Bill).where(Bill.bill_no == "B-1001"))
    assert str(bill.total) == "740.00"  # 2*280 + 190 - 10
    assert bill.sold_at.isoformat().startswith("2026-10-05T09:30")  # 14:30 Karachi = 09:30 UTC
    refund = db.scalar(select(Bill).where(Bill.bill_no == "B-2002"))
    assert refund.is_refund and str(refund.total) == "-280.00"
    price = db.scalar(select(BillLine.unit_price).join(Product).where(Product.sku == "SKU-3"))
    assert str(price) == "1650.00"  # thousand separator handled


def test_every_check_rejects_its_row_with_a_reason(client, headers):
    report = upload(client, headers, "sales", "sales_bad.csv")

    assert report["status"] == "done"
    assert (report["rows_total"], report["rows_ok"], report["rows_bad"]) == (11, 1, 10)
    reasons = {int(row["Row"]): row["Reason"] for row in errors_csv(client, headers, report["id"])}
    assert "Date and time is missing" in reasons[3]
    assert "cannot be read as DD/MM/YYYY" in reasons[4]
    assert "in the future" in reasons[5]
    assert "Quantity is zero" in reasons[6]
    assert "only allowed when the row is a refund" in reasons[7]
    assert "Price is negative" in reasons[8]
    assert "Branch code 'BR99' is not set up" in reasons[9]
    assert "Duplicate line: same as row 2" in reasons[10]
    assert "is not a number" in reasons[12]
    # The good line of a bill with a bad line is rejected too (no half bills).
    assert "Another line of this bill was rejected (row 12)" in reasons[11]


def test_date_format_follows_store_settings(client, db, headers, shop):
    shop.date_format = "MM/DD/YYYY"
    db.merge(shop)
    db.commit()
    content = b"Branch,Bill No,Date,SKU,Qty,Price\nBR01,X-1,10/05/2026,SKU-1,1,10\n"

    upload(client, headers, "sales", "us.csv", content)

    assert db.scalar(select(Bill.sold_at)).month == 10


def test_duplicate_bills_are_skipped_on_second_upload(client, db, headers, shop):
    upload(client, headers, "sales", "sales_good.csv")

    again = upload(client, headers, "sales", "sales_good.csv")

    assert (again["rows_ok"], again["rows_skipped"]) == (0, 4)
    assert count(db, Bill, Bill.store_id == shop.id) == 3


def test_staff_needs_upload_permission(client, db, shop, make_user):
    staff = make_user("staff@example.com", Role.STAFF, shop)
    headers = login_headers(client, "staff@example.com")
    files = {"file": ("s.csv", (FIXTURES / "sales_good.csv").read_bytes())}

    denied = client.post(
        "/api/v1/data/uploads", data={"kind": "sales"}, files=files, headers=headers
    )
    assert denied.status_code == 403

    db.add(UserPermission(user_id=staff.id, can_upload=True))
    db.commit()
    report = upload(client, headers, "sales", "sales_good.csv")
    # Staff without branch access: every row is rejected with a clear reason.
    assert report["rows_bad"] == 4
    assert "do not have access to branch" in errors_csv(client, headers, report["id"])[0]["Reason"]


# ---------- Products and stock ----------


def test_products_upload_sets_costs_and_skips_unchanged(client, db, headers, shop):
    first = upload(client, headers, "products", "products.csv")
    second = upload(client, headers, "products", "products.csv")

    assert (first["rows_ok"], first["rows_bad"]) == (8, 0)
    assert (second["rows_ok"], second["rows_skipped"]) == (0, 8)
    cost = db.scalar(select(Product.cost_price).where(Product.sku == "SKU-3"))
    assert str(cost) == "1400.00"


def test_stock_upload_creates_unknown_products(client, db, headers, shop):
    report = upload(client, headers, "stock", "stock.csv")

    assert (report["rows_ok"], report["rows_bad"]) == (3, 0)
    assert count(db, StockLevel, StockLevel.store_id == shop.id) == 3
    assert db.scalar(select(Product.name).where(Product.sku == "SKU-9")) == "Brand New Item"


def test_excel_upload(client, headers):
    buffer = io.BytesIO()
    import pandas as pd

    pd.DataFrame(
        {"SKU": ["X1"], "Product Name": ["Excel Tea"], "Category": ["Tea"], "Cost Price": [99]}
    ).to_excel(buffer, index=False)
    report = upload(client, headers, "products", "products.xlsx", buffer.getvalue())
    assert (report["status"], report["rows_ok"]) == ("done", 1)


# ---------- Delete ----------


def test_delete_removes_only_rows_from_that_upload(client, db, headers, shop):
    first = upload(client, headers, "sales", "sales_good.csv")
    second = upload(
        client,
        headers,
        "sales",
        "more.csv",
        b"Branch,Bill No,Date,SKU,Item Desc,Qty,Price\nBR01,B-9001,08/10/2026,SKU-1,Milk,1,280\n",
    )
    assert second["rows_ok"] == 1

    response = client.delete(f"/api/v1/data/uploads/{first['id']}", headers=headers)

    assert response.status_code == 204
    assert [b for (b,) in db.execute(select(Bill.bill_no))] == ["B-9001"]
    assert count(db, BillLine) == 1
    # SKU-1 is still used by the second upload, so it stays; the others are removed.
    assert sorted(db.scalars(select(Product.sku))) == ["SKU-1"]
    ids = [u["id"] for u in client.get("/api/v1/data/uploads", headers=headers).json()]
    assert ids == [second["id"]]


# ---------- Product matching ----------


def test_matching_finds_known_pairs_and_never_merges_by_itself(client, db, headers, shop):
    upload(client, headers, "products", "products.csv")

    matches = client.get("/api/v1/data/product-matches", headers=headers).json()

    pairs = {frozenset((m["product_a"]["sku"], m["product_b"]["sku"])) for m in matches}
    assert pairs == {frozenset(("SKU-4", "SKU-5")), frozenset(("SKU-2", "SKU-6"))}
    assert count(db, Product, Product.is_active.is_(True)) == 8  # nothing merged
    assert all(m["status"] == "new" for m in matches)


def test_merge_moves_sales_and_retires_the_other_product(client, db, headers, shop):
    upload(client, headers, "products", "products.csv")
    upload(
        client,
        headers,
        "sales",
        "cola.csv",
        b"Branch,Bill No,Date,SKU,Qty,Price\nBR01,C-1,05/10/2026,SKU-5,2,180\n",
    )
    match = next(
        m
        for m in client.get("/api/v1/data/product-matches", headers=headers).json()
        if {m["product_a"]["sku"], m["product_b"]["sku"]} == {"SKU-4", "SKU-5"}
    )
    keep = "a" if match["product_a"]["sku"] == "SKU-4" else "b"

    merged = client.post(
        f"/api/v1/data/product-matches/{match['id']}/merge", json={"keep": keep}, headers=headers
    )

    assert merged.json()["status"] == "merged"
    kept_id = db.scalar(select(Product.id).where(Product.sku == "SKU-4"))
    assert db.scalar(select(BillLine.product_id)) == kept_id
    retired = db.scalar(select(Product).where(Product.sku == "SKU-5"))
    assert not retired.is_active and retired.merged_into_id == kept_id
    # A later upload that still uses the old SKU lands on the kept product.
    upload(
        client,
        headers,
        "sales",
        "cola2.csv",
        b"Branch,Bill No,Date,SKU,Qty,Price\nBR01,C-2,06/10/2026,SKU-5,1,180\n",
    )
    assert set(db.scalars(select(BillLine.product_id))) == {kept_id}
    again = client.post(
        f"/api/v1/data/product-matches/{match['id']}/merge", json={"keep": keep}, headers=headers
    )
    assert again.status_code == 409


def test_reject_suggestion(client, db, headers):
    upload(client, headers, "products", "products.csv")
    match = client.get("/api/v1/data/product-matches", headers=headers).json()[0]

    response = client.post(f"/api/v1/data/product-matches/{match['id']}/reject", headers=headers)

    assert response.json()["status"] == "rejected"
    rejected = client.get("/api/v1/data/product-matches?status=rejected", headers=headers).json()
    assert [m["id"] for m in rejected] == [match["id"]]
    # Running matching again does not bring the rejected pair back.
    upload(client, headers, "products", "products.csv")
    assert count(db, ProductMatchSuggestion) == 2


# ---------- Readiness and templates ----------


def test_readiness_before_and_after_data(client, headers):
    before = {r["app"]: r for r in client.get("/api/v1/data/readiness", headers=headers).json()}
    assert not any(r["ready"] for r in before.values())
    assert "Upload sales" in before["stock"]["missing"][0]

    upload(client, headers, "sales", "sales_good.csv")
    upload(client, headers, "products", "products.csv")
    after = {r["app"]: r for r in client.get("/api/v1/data/readiness", headers=headers).json()}

    assert after["assortment"]["ready"] and after["pricing"]["ready"]
    assert after["stock"]["missing"] == ["Upload stock levels."]
    assert after["assistant"]["ready"]


@pytest.mark.parametrize("kind", ["sales", "products", "stock"])
def test_templates_can_be_downloaded_and_uploaded(client, headers, kind):
    template = client.get(f"/api/v1/data/templates/{kind}.csv", headers=headers)
    assert template.status_code == 200
    header = template.text.splitlines()[0]
    assert "," in header
    preview = client.post(
        "/api/v1/data/uploads/preview",
        data={"kind": kind},
        files={"file": (f"{kind}.csv", template.content)},
        headers=headers,
    ).json()
    assert preview["problems"] == []


# ---------- Multi-tenant isolation ----------


def test_store_b_cannot_see_or_change_store_a_data(client, headers, make_store, make_user):
    report = upload(client, headers, "products", "products.csv")
    other = make_store("Other Mart")
    make_user("other@example.com", Role.STORE_ADMIN, other)
    other_headers = login_headers(client, "other@example.com")
    upload_url = f"/api/v1/data/uploads/{report['id']}"

    assert client.get("/api/v1/data/uploads", headers=other_headers).json() == []
    assert client.get(upload_url, headers=other_headers).status_code == 404
    assert client.get(f"{upload_url}/errors.csv", headers=other_headers).status_code == 404
    assert client.delete(upload_url, headers=other_headers).status_code == 404
    assert client.get("/api/v1/data/product-matches", headers=other_headers).json() == []
    match_id = client.get("/api/v1/data/product-matches", headers=headers).json()[0]["id"]
    merge = client.post(
        f"/api/v1/data/product-matches/{match_id}/merge", json={}, headers=other_headers
    )
    assert merge.status_code == 404
    readiness = client.get("/api/v1/data/readiness", headers=other_headers).json()
    assert not any(r["ready"] for r in readiness)


def test_upload_limits_are_published(client, headers):
    body = client.get("/api/v1/data/limits", headers=headers).json()
    assert body == {"max_file_mb": 20, "max_rows": limits.MAX_ROWS}
