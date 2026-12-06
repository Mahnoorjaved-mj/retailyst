"""Write checked rows to the database in batches. The caller owns the transaction.

Each loader returns (rows_loaded, rows_already_loaded).
"""

import uuid
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import insert, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from core.backend.datahub.limits import INSERT_BATCH
from core.backend.datahub.models import Bill, BillLine, CostHistory, Product, StockLevel
from core.backend.datahub.normalize import name_key
from core.backend.datahub.validate import Context

CENT = Decimal("0.01")


def _batches(items: list, size: int = INSERT_BATCH):
    for start in range(0, len(items), size):
        yield items[start : start + size]


class ProductResolver:
    """Find a product by SKU or by cleaned name; create it if it is new.

    A merged product points to the product that was kept, so old names still land there.
    """

    def __init__(self, db: Session, store_id: uuid.UUID, upload_id: uuid.UUID | None):
        self.db = db
        self.store_id = store_id
        self.upload_id = upload_id
        self.by_sku: dict[str, Product] = {}
        self.by_name: dict[str, Product] = {}
        self.by_id: dict[uuid.UUID, Product] = {}
        self.new: list[Product] = []
        for product in db.scalars(select(Product).where(Product.store_id == store_id)):
            self.by_id[product.id] = product
            if product.sku:
                self.by_sku[product.sku.upper()] = product
            self.by_name.setdefault(product.name_key, product)

    def _follow_merge(self, product: Product) -> Product:
        while product.merged_into_id and product.merged_into_id in self.by_id:
            product = self.by_id[product.merged_into_id]
        return product

    def find(self, sku: str | None, name: str | None) -> Product | None:
        product = None
        if sku:
            product = self.by_sku.get(sku.upper())
        if product is None and name:
            candidate = self.by_name.get(name_key(name))
            # Same name, no SKU yet: it is the same product, so give it this SKU.
            if candidate and (not sku or not candidate.sku):
                product = candidate
                if sku and not candidate.sku:
                    candidate.sku = sku
                    self.by_sku[sku.upper()] = candidate
        return self._follow_merge(product) if product else None

    def get_or_create(self, sku: str | None, name: str | None, **fields) -> Product:
        product = self.find(sku, name)
        if product:
            return product
        product = Product(
            id=uuid.uuid4(),
            store_id=self.store_id,
            sku=sku,
            name=name or sku,
            name_key=name_key(name or sku),
            upload_id=self.upload_id,
            is_active=True,
            **fields,
        )
        self.new.append(product)
        self.by_id[product.id] = product
        if sku:
            self.by_sku[sku.upper()] = product
        self.by_name.setdefault(product.name_key, product)
        return product

    def save_new(self) -> int:
        """Insert the new products in batches. Returns how many were created."""
        rows = [
            {
                "id": p.id,
                "store_id": p.store_id,
                "sku": p.sku,
                "name": p.name,
                "name_key": p.name_key,
                "category": p.category,
                "unit": p.unit,
                "cost_price": p.cost_price,
                "is_active": True,
                "upload_id": p.upload_id,
            }
            for p in self.new
        ]
        for batch in _batches(rows):
            self.db.execute(insert(Product), batch)
        count = len(self.new)
        self.new = []
        return count


def load_sales(
    db: Session, ctx: Context, upload_id: uuid.UUID, rows: list[dict]
) -> tuple[int, int]:
    inserted = insert_bills(db, ctx, rows, upload_id=upload_id, source="upload")
    loaded = sum(1 for row in rows if (row["branch_id"], row["bill_no"]) in inserted)
    return loaded, len(rows) - loaded


def insert_bills(
    db: Session,
    ctx: Context,
    rows: list[dict],
    upload_id: uuid.UUID | None,
    source: str,
) -> set[tuple]:
    """Save checked sales lines as bills. Returns the (branch_id, bill_no) keys saved now.

    Bills that already exist (same store, branch and bill number) are skipped. Used by
    uploads and by the POS webhook, so both have the same duplicate protection.
    """
    bills: dict[tuple, list[dict]] = defaultdict(list)
    for row in rows:
        bills[(row["branch_id"], row["bill_no"])].append(row)
    if not bills:
        return set()

    # Bills already in the database are skipped. A quick look in the file's date range
    # (indexed) avoids extra work; ON CONFLICT below is the final guard.
    first = min(row["sold_at"] for row in rows) - timedelta(days=1)
    last = max(row["sold_at"] for row in rows) + timedelta(days=1)
    existing = set(
        db.execute(
            select(Bill.branch_id, Bill.bill_no).where(
                Bill.store_id == ctx.store_id, Bill.sold_at.between(first, last)
            )
        ).all()
    )
    new_bills = {key: lines for key, lines in bills.items() if key not in existing}

    resolver = ProductResolver(db, ctx.store_id, upload_id)
    for lines in new_bills.values():
        for line in lines:
            product = resolver.get_or_create(
                line["sku"], line["product"], category=line["category"]
            )
            line["product_id"] = product.id
    resolver.save_new()
    db.flush()

    bill_rows = [
        {
            "store_id": ctx.store_id,
            "branch_id": branch_id,
            "bill_no": bill_no,
            "sold_at": min(line["sold_at"] for line in lines),
            "total": sum(
                (line["qty"] * line["unit_price"] - line["discount"] for line in lines),
                Decimal(0),
            ).quantize(CENT),
            "source": source,
            "upload_id": upload_id,
            "is_refund": any(line["is_refund"] for line in lines),
        }
        for (branch_id, bill_no), lines in new_bills.items()
    ]
    bill_ids: dict[tuple, int] = {}
    statement = (
        pg_insert(Bill)
        .on_conflict_do_nothing(index_elements=["store_id", "branch_id", "bill_no"])
        .returning(Bill.id, Bill.branch_id, Bill.bill_no)
    )
    for batch in _batches(bill_rows):
        for bill_id, branch_id, bill_no in db.execute(statement, batch):
            bill_ids[(branch_id, bill_no)] = bill_id

    line_rows = [
        {
            "store_id": ctx.store_id,
            "bill_id": bill_ids[key],
            "product_id": line["product_id"],
            "qty": line["qty"],
            "unit_price": line["unit_price"],
            "discount": line["discount"],
        }
        for key, lines in new_bills.items()
        if key in bill_ids
        for line in lines
    ]
    for batch in _batches(line_rows, 5_000):
        db.execute(insert(BillLine), batch)
    return set(bill_ids)


def load_products(
    db: Session, ctx: Context, upload_id: uuid.UUID, rows: list[dict]
) -> tuple[int, int]:
    resolver = ProductResolver(db, ctx.store_id, upload_id)
    loaded = skipped = 0
    costs: list[tuple[Product, Decimal]] = []
    for row in rows:
        product = resolver.find(row["sku"], row["product"])
        if product is None:
            product = resolver.get_or_create(
                row["sku"],
                row["product"],
                category=row["category"],
                unit=row["unit"],
                cost_price=row["cost_price"],
            )
            if row["cost_price"] is not None:
                costs.append((product, row["cost_price"]))
            loaded += 1
            continue
        changed = False
        for field in ("category", "unit"):
            if row[field] and getattr(product, field) != row[field]:
                setattr(product, field, row[field])
                changed = True
        if row["cost_price"] is not None and product.cost_price != row["cost_price"]:
            product.cost_price = row["cost_price"]
            costs.append((product, row["cost_price"]))
            changed = True
        if changed:
            loaded += 1
        else:
            skipped += 1
    resolver.save_new()
    db.flush()
    history = [
        {
            "store_id": ctx.store_id,
            "product_id": product.id,
            "cost": cost,
            "valid_from": ctx.today,
            "upload_id": upload_id,
        }
        for product, cost in costs
    ]
    for batch in _batches(history):
        db.execute(insert(CostHistory), batch)
    return loaded, skipped


def load_stock(
    db: Session, ctx: Context, upload_id: uuid.UUID, rows: list[dict]
) -> tuple[int, int]:
    resolver = ProductResolver(db, ctx.store_id, upload_id)
    for row in rows:
        row["product_id"] = resolver.get_or_create(row["sku"], row["product"]).id
    resolver.save_new()
    db.flush()

    dates: set[date] = {row["as_of"] for row in rows}
    existing = {
        (s.branch_id, s.product_id, s.as_of): s
        for s in db.scalars(
            select(StockLevel).where(
                StockLevel.store_id == ctx.store_id, StockLevel.as_of.in_(dates)
            )
        )
    }
    loaded = skipped = 0
    new_rows = []
    for row in rows:
        key = (row["branch_id"], row["product_id"], row["as_of"])
        current = existing.get(key)
        if current is None:
            new_rows.append(
                {
                    "store_id": ctx.store_id,
                    "branch_id": row["branch_id"],
                    "product_id": row["product_id"],
                    "qty": row["qty"],
                    "as_of": row["as_of"],
                    "upload_id": upload_id,
                }
            )
            loaded += 1
        elif current.qty == row["qty"]:
            skipped += 1
        else:
            db.execute(
                update(StockLevel)
                .where(StockLevel.id == current.id)
                .values(qty=row["qty"], upload_id=upload_id)
            )
            loaded += 1
    for batch in _batches(new_rows):
        db.execute(insert(StockLevel), batch)
    return loaded, skipped


LOADERS = {"sales": load_sales, "products": load_products, "stock": load_stock}
