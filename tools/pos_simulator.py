"""POS simulator: sends fake sales bills to the Retailyst webhook, signed like a real POS.

Use it to test the webhook without a real shop. Standard library only.

Run from the repo root (backend running, a webhook key created in Settings > POS webhook):

    python tools/pos_simulator.py --key-id whk_... --secret <secret> --bills 20

Useful options:
    --branch BR02             branch code to sell from (default BR01)
    --products ml/data/demo/products.csv   take SKUs, names and prices from this file
    --resend 3                send the first 3 bills again (they must come back as duplicates)
    --bad-signature           send one request with a wrong signature (must get 401)
    --batch 10                bills per request (default 10, max 500)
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
from datetime import datetime, timedelta
from pathlib import Path

DEFAULT_URL = "http://localhost:8000/api/v1/webhooks/pos/sales"
FALLBACK_PRODUCTS = [
    ("SKU-00001", "Nestle Milk Pak 1L", 280.0),
    ("SKU-00002", "Dawn Bread Large", 190.0),
    ("SKU-00003", "Tapal Danedar 950g", 1650.0),
    ("SKU-00004", "Coca Cola 1.5L", 180.0),
    ("SKU-00005", "Lays Masala 50g", 70.0),
]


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


def make_bill(branch: str, number: int, products, run_id: str) -> dict:
    lines = []
    for sku, name, price in random.sample(products, k=random.randint(1, min(5, len(products)))):
        lines.append(
            {"sku": sku, "product": name, "qty": random.randint(1, 3), "unit_price": price}
        )
    sold_at = datetime.now().astimezone() - timedelta(minutes=random.randint(0, 120))
    return {
        "branch_code": branch,
        "bill_no": f"{branch}-SIM-{run_id}-{number:05d}",
        "sold_at": sold_at.isoformat(timespec="seconds"),
        "lines": lines,
    }


def send(url: str, key_id: str, secret: str, bills: list[dict], bad_signature=False):
    body = json.dumps({"bills": bills}).encode()
    timestamp = str(int(time.time()))
    signature = sign(secret + ("x" if bad_signature else ""), timestamp, body)
    request = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "X-Retailyst-Key": key_id,
            "X-Retailyst-Timestamp": timestamp,
            "X-Retailyst-Signature": signature,
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read() or b"{}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Send fake POS sales to Retailyst.")
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--key-id", required=True)
    parser.add_argument("--secret", required=True)
    parser.add_argument("--branch", default="BR01")
    parser.add_argument("--bills", type=int, default=20)
    parser.add_argument("--batch", type=int, default=10)
    parser.add_argument("--products", default="ml/data/demo/products.csv")
    parser.add_argument("--resend", type=int, default=0, help="send the first N bills again")
    parser.add_argument("--bad-signature", action="store_true")
    parser.add_argument("--seed", type=int, default=None)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    random.seed(args.seed)
    products = load_products(args.products)
    run_id = datetime.now().strftime("%H%M%S")
    bills = [make_bill(args.branch, i + 1, products, run_id) for i in range(args.bills)]
    batch = max(1, min(args.batch, 500))
    totals = {"accepted": 0, "duplicates": 0, "rejected": 0}

    for start in range(0, len(bills), batch):
        status, reply = send(args.url, args.key_id, args.secret, bills[start : start + batch])
        print(f"POST {len(bills[start : start + batch])} bills -> {status} {reply}")
        if status != 200:
            return 1
        totals["accepted"] += reply["accepted"]
        totals["duplicates"] += reply["duplicates"]
        totals["rejected"] += len(reply["rejected"])

    if args.resend:
        status, reply = send(args.url, args.key_id, args.secret, bills[: args.resend])
        print(f"RESEND {args.resend} bills -> {status} {reply}")
        totals["duplicates"] += reply.get("duplicates", 0)

    if args.bad_signature:
        status, reply = send(args.url, args.key_id, args.secret, bills[:1], bad_signature=True)
        print(f"BAD SIGNATURE -> {status} {reply} (expected 401)")

    print(f"Done: {totals}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
