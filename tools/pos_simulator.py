"""POS simulator: sends realistic sales bills to Retailyst, signed like a real POS.

Use it to test the POS webhook without a real shop. Standard library only.

Run from the repo root (backend running; key made in Settings > POS webhook):

    python tools/pos_simulator.py --store-key-id whk_... --secret <secret> --count 20

Options:
    --url URL           default http://localhost:8000/api/v1/ingest/sales
    --rate N            bills per minute (default 60); 0 = as fast as possible
    --count N           how many bills to send (default 20)
    --branch CODE       branch code (default BR01)
    --bad N             make N of the bills invalid (zero quantity, negative price, ...)
    --duplicate N       send N of the bills a second time (must come back as duplicates)
    --products FILE     take SKUs, names and prices from a products CSV
                        (default ml/data/demo/products.csv, made by tools/make_demo_data.py)
"""

import argparse
import csv
import hashlib
import hmac
import json
import random
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

DEFAULT_URL = "http://localhost:8000/api/v1/ingest/sales"
FALLBACK_PRODUCTS = [
    ("SKU-00001", "Nestle Milk Pak 1L", 280.0),
    ("SKU-00002", "Dawn Bread Large", 190.0),
    ("SKU-00003", "Tapal Danedar 950g", 1650.0),
    ("SKU-00004", "Coca Cola 1.5L", 180.0),
    ("SKU-00005", "Lays Masala 50g", 70.0),
]
BAD_KINDS = ("zero quantity", "negative price", "unknown branch", "future date")


def sign(secret: str, timestamp: str, body: bytes) -> str:
    """Same rule as the server: HMAC-SHA256(secret, "<timestamp>.<body>")."""
    digest = hmac.new(secret.encode(), timestamp.encode() + b"." + body, hashlib.sha256)
    return "sha256=" + digest.hexdigest()


def load_products(path: str | None) -> list[tuple[str, str, float]]:
    if not path or not Path(path).exists():
        return FALLBACK_PRODUCTS
    products = []
    with open(path, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            cost = float(row["Cost Price"].replace(",", "") or 0)
            products.append((row["SKU"], row["Product Name"], round(cost * 1.25, 2)))
    return products or FALLBACK_PRODUCTS


def make_bill(branch: str, number: int, products, run_id: str, bad: str | None) -> dict:
    picked = random.sample(products, k=random.randint(1, min(5, len(products))))
    lines = [
        {"sku": sku, "product": name, "qty": random.randint(1, 3), "unit_price": price}
        for sku, name, price in picked
    ]
    sold_at = datetime.now().astimezone()
    bill = {
        "branch_code": branch,
        "bill_no": f"{branch}-SIM-{run_id}-{number:05d}",
        "sold_at": sold_at.isoformat(timespec="seconds"),
        "lines": lines,
    }
    if bad == "zero quantity":
        lines[0]["qty"] = 0
    elif bad == "negative price":
        lines[0]["unit_price"] = -10
    elif bad == "unknown branch":
        bill["branch_code"] = "BR99"
    elif bad == "future date":
        bill["sold_at"] = sold_at.replace(year=sold_at.year + 1).isoformat(timespec="seconds")
    return bill


def send(url: str, key_id: str, secret: str, bills: list[dict]) -> tuple[int, dict]:
    body = json.dumps({"bills": bills}).encode()
    timestamp = str(int(time.time()))
    request = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "X-Retailyst-Key-Id": key_id,
            "X-Retailyst-Timestamp": timestamp,
            "X-Retailyst-Signature": sign(secret, timestamp, body),
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return response.status, json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read() or b"{}")
    except urllib.error.URLError as error:
        return 0, {"detail": f"Cannot reach {url}: {error.reason}"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Send signed fake POS sales to Retailyst.")
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--store-key-id", required=True)
    parser.add_argument("--secret", required=True)
    parser.add_argument("--rate", type=float, default=60, help="bills per minute; 0 = no wait")
    parser.add_argument("--count", type=int, default=20)
    parser.add_argument("--branch", default="BR01")
    parser.add_argument("--bad", type=int, default=0, help="number of invalid bills")
    parser.add_argument("--duplicate", type=int, default=0, help="bills to send twice")
    parser.add_argument("--products", default="ml/data/demo/products.csv")
    parser.add_argument("--seed", type=int, default=None)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    random.seed(args.seed)
    products = load_products(args.products)
    run_id = datetime.now().strftime("%H%M%S")
    bad_numbers = set(random.sample(range(args.count), k=min(args.bad, args.count)))
    bills = [
        make_bill(
            args.branch,
            i + 1,
            products,
            run_id,
            random.choice(BAD_KINDS) if i in bad_numbers else None,
        )
        for i in range(args.count)
    ]
    resend = bills[: args.duplicate]
    pause = 60 / args.rate if args.rate > 0 else 0
    totals = {"queued": 0, "duplicate": 0, "errors": 0}

    for number, bill in enumerate(bills + resend, start=1):
        status, reply = send(args.url, args.store_key_id, args.secret, [bill])
        tag = "RESEND " if number > len(bills) else ""
        print(f"{tag}{bill['bill_no']} -> {status} {reply}")
        if status == 202:
            totals["queued"] += 1
        elif status == 200 and reply.get("duplicate"):
            totals["duplicate"] += 1
        else:
            totals["errors"] += 1
            if status in (0, 401, 403, 503):
                print("Stopping: fix the key, secret, URL or server first.")
                return 1
        if pause:
            time.sleep(pause)

    print(f"Done: {totals}. Invalid bills are queued and then rejected with reasons; ")
    print("see Settings > POS webhook in the app.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
