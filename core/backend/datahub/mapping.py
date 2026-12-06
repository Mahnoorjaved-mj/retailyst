"""Our standard fields per upload kind, and a guess of which file column is which field."""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Field:
    name: str
    label: str
    required: bool = False


FIELDS: dict[str, list[Field]] = {
    "sales": [
        Field("branch_code", "Branch code", True),
        Field("bill_no", "Bill number", True),
        Field("sold_at", "Date and time", True),
        Field("sku", "SKU / item code"),
        Field("product", "Product name"),
        Field("qty", "Quantity", True),
        Field("unit_price", "Unit price", True),
        Field("discount", "Discount"),
        Field("is_refund", "Refund flag"),
        Field("category", "Category"),
    ],
    "products": [
        Field("sku", "SKU / item code"),
        Field("product", "Product name", True),
        Field("category", "Category"),
        Field("unit", "Unit"),
        Field("cost_price", "Cost price"),
    ],
    "stock": [
        Field("branch_code", "Branch code", True),
        Field("sku", "SKU / item code"),
        Field("product", "Product name"),
        Field("qty", "Quantity on hand", True),
        Field("as_of", "Stock date"),
    ],
}

# At least one of these must be mapped (a product is found by SKU or by name).
ONE_OF: dict[str, tuple[str, ...]] = {"sales": ("sku", "product"), "stock": ("sku", "product")}

# Column names seen in real POS exports, written in "squashed" form (lower case, letters only).
SYNONYMS: dict[str, list[str]] = {
    "branch_code": [
        "branchcode",
        "branch",
        "branchid",
        "branchno",
        "storecode",
        "store",
        "outletcode",
        "outlet",
        "shopcode",
        "shop",
        "location",
        "site",
    ],
    "bill_no": [
        "billno",
        "billnumber",
        "bill",
        "billid",
        "invoiceno",
        "invoicenumber",
        "invoice",
        "receiptno",
        "receiptnumber",
        "receipt",
        "transactionid",
        "transactionno",
        "transaction",
        "txnid",
        "orderno",
        "orderid",
        "voucherno",
    ],
    "sold_at": [
        "date",
        "datetime",
        "billdate",
        "saledate",
        "salesdate",
        "invoicedate",
        "transactiondate",
        "txndate",
        "trxdate",
        "docdate",
        "orderdate",
        "solddate",
        "soldat",
        "timestamp",
        "createdat",
        "time",
    ],
    "sku": [
        "sku",
        "skucode",
        "itemcode",
        "productcode",
        "barcode",
        "code",
        "articleno",
        "articlecode",
        "itemno",
        "itemid",
        "productid",
        "plu",
    ],
    "product": [
        "productname",
        "product",
        "itemname",
        "item",
        "itemdesc",
        "itemdescription",
        "description",
        "productdescription",
        "articlename",
        "article",
        "name",
    ],
    "qty": [
        "qty",
        "quantity",
        "units",
        "unitssold",
        "qtysold",
        "soldqty",
        "saleqty",
        "pcs",
        "qtyonhand",
        "onhand",
        "stockqty",
        "stock",
        "closingstock",
        "balance",
        "inhand",
        "quantityonhand",
        "count",
    ],
    "unit_price": [
        "price",
        "unitprice",
        "rate",
        "saleprice",
        "sellingprice",
        "retailprice",
        "priceperunit",
        "mrp",
    ],
    "discount": ["discount", "disc", "discountamount", "discamt", "discountrs"],
    "is_refund": ["refund", "isrefund", "return", "isreturn", "returned", "refundflag"],
    "category": [
        "category",
        "productcategory",
        "itemcategory",
        "department",
        "dept",
        "group",
        "itemgroup",
        "cat",
    ],
    "unit": ["unit", "uom", "unitofmeasure", "measure"],
    "cost_price": [
        "costprice",
        "cost",
        "unitcost",
        "purchaseprice",
        "buyingprice",
        "costrate",
        "cp",
    ],
    "as_of": ["asof", "asondate", "ason", "stockdate", "date", "countdate"],
}


def squash(column: str) -> str:
    return re.sub(r"[^a-z]", "", column.lower())


def guess_mapping(columns: list[str], kind: str) -> dict[str, str]:
    """Return {field: column} for the fields we can recognise. The user confirms it."""
    squashed = {col: squash(col) for col in columns}
    mapping: dict[str, str] = {}
    used: set[str] = set()

    for exact in (True, False):
        for field in FIELDS[kind]:
            if field.name in mapping:
                continue
            for synonym in SYNONYMS[field.name]:
                match = next(
                    (
                        col
                        for col, sq in squashed.items()
                        if col not in used
                        and (sq == synonym if exact else len(synonym) >= 5 and synonym in sq)
                    ),
                    None,
                )
                if match:
                    mapping[field.name] = match
                    used.add(match)
                    break
    return mapping


def mapping_problems(mapping: dict[str, str], kind: str, columns: list[str]) -> list[str]:
    """Empty list = the mapping can be used for this file."""
    problems = []
    known = {f.name for f in FIELDS[kind]}
    labels = {f.name: f.label for f in FIELDS[kind]}
    for field, column in mapping.items():
        if field not in known:
            problems.append(f"Unknown field '{field}'.")
        elif column not in columns:
            problems.append(f"Column '{column}' (for {labels[field]}) is not in the file.")
    for field in FIELDS[kind]:
        if field.required and not mapping.get(field.name):
            problems.append(f"Choose a column for {field.label}.")
    one_of = ONE_OF.get(kind)
    if one_of and not any(mapping.get(f) for f in one_of):
        problems.append("Choose a column for the SKU or the product name (or both).")
    chosen = [c for c in mapping.values() if c]
    if len(chosen) != len(set(chosen)):
        problems.append("The same column is chosen for two fields.")
    return problems
