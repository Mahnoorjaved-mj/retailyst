# Connect your POS to Retailyst

Purpose: step-by-step guide for a store (and its POS company) to send each sale to Retailyst automatically.

## 1. Get your key

1. Log in to Retailyst as the **Store Admin**.
2. Open **Settings > POS webhook** and click **Create key**.
3. Copy the three values from the box. The secret is shown **only once**:

| Value | Example | Where it goes in the POS |
|-------|---------|--------------------------|
| Endpoint URL | `https://<your-retailyst-address>/api/v1/ingest/sales` | "Webhook URL" or "Callback URL" |
| Key ID | `whk_Vb3k...` | Header `X-Retailyst-Key-Id` |
| Secret | 64 letters and digits | Used to sign each request. Never send it in a request |

Lost the secret, or someone else may have it? Click **Rotate key**. The old key stops working at once.

## 2. What to send

`POST` the endpoint with `Content-Type: application/json`. One bill, or up to 500 bills, per request. At most 1 MB.

```json
{
  "bills": [
    {
      "branch_code": "BR01",
      "bill_no": "BR01-000123",
      "sold_at": "2026-12-06T14:30:00+05:00",
      "is_refund": false,
      "lines": [
        {"sku": "SKU-00001", "product": "Nestle Milk Pak 1L", "qty": 2, "unit_price": 280.00, "discount": 0},
        {"sku": "SKU-00002", "product": "Dawn Bread Large", "qty": 1, "unit_price": 190.00}
      ]
    }
  ]
}
```

| Field | Required | Notes |
|-------|----------|-------|
| `branch_code` | Yes | Must match a branch in **Settings > Branches** |
| `bill_no` | Yes | Unique per branch. Sending the same bill again is safe: it is saved only once |
| `sold_at` | Yes | ISO 8601. Without a time zone, the store's time zone is used |
| `is_refund` | No | `true` for refunds and voids. Only then may quantities be negative |
| `lines[].sku` / `lines[].product` | One of them | SKU is best. New products are created automatically |
| `lines[].qty`, `lines[].unit_price` | Yes | Quantity not zero; price not negative |
| `lines[].discount` | No | Amount, not percent. Default 0 |
| `test` | No | `true` = check only, nothing is saved |

## 3. Sign the request

Add three headers:

```
X-Retailyst-Key-Id: <key id>
X-Retailyst-Timestamp: <current Unix time in seconds>
X-Retailyst-Signature: sha256=<hex of HMAC-SHA256(secret, timestamp + "." + raw body)>
```

- Sign the **exact bytes** you send. Do not reformat the JSON after signing.
- The timestamp must be within **5 minutes** of our clock. Keep the POS clock correct (internet time).

### Python

```python
import hashlib, hmac, json, time, urllib.request

KEY_ID, SECRET = "whk_...", "..."
URL = "https://<your-retailyst-address>/api/v1/ingest/sales"

body = json.dumps({"bills": [bill]}).encode()
timestamp = str(int(time.time()))
signature = hmac.new(SECRET.encode(), timestamp.encode() + b"." + body, hashlib.sha256).hexdigest()
request = urllib.request.Request(
    URL,
    data=body,
    method="POST",
    headers={
        "Content-Type": "application/json",
        "X-Retailyst-Key-Id": KEY_ID,
        "X-Retailyst-Timestamp": timestamp,
        "X-Retailyst-Signature": "sha256=" + signature,
    },
)
print(urllib.request.urlopen(request).read())
```

### JavaScript (Node.js 18+)

```javascript
import crypto from "node:crypto";

const KEY_ID = "whk_...";
const SECRET = "...";
const URL = "https://<your-retailyst-address>/api/v1/ingest/sales";

const body = JSON.stringify({ bills: [bill] });
const timestamp = Math.floor(Date.now() / 1000).toString();
const signature = crypto.createHmac("sha256", SECRET).update(`${timestamp}.${body}`).digest("hex");

const response = await fetch(URL, {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    "X-Retailyst-Key-Id": KEY_ID,
    "X-Retailyst-Timestamp": timestamp,
    "X-Retailyst-Signature": `sha256=${signature}`,
  },
  body,
});
console.log(response.status, await response.json());
```

## 4. Replies

| Code | Meaning | What to do |
|------|---------|------------|
| 202 | Received. Saved for loading in the background. Reply has `event_id` and `duplicate_bills` | Nothing. Check **Settings > POS webhook > Problems** for rejected bills |
| 200 | `"duplicate": true`: every bill was already saved. Or `"test": true` for a test sale | Nothing. Safe to resend |
| 401 | Missing headers, wrong key ID, wrong signature, or timestamp more than 5 minutes off | Check the key, the secret, the signing rule and the POS clock |
| 403 | The store is suspended | Contact Retailyst support |
| 413 | Body bigger than 1 MB | Send fewer bills per request |
| 422 | The JSON does not match the format above. The reply lists the fields | Fix the format |
| 429 | More than 120 requests in one minute | Wait 60 seconds (`Retry-After`), or send more bills per request |
| 503 | The webhook is not set up on the server | Contact Retailyst support |

A bill with a bad line (zero quantity, negative price, unknown branch, date in the future, negative quantity without `is_refund`) is **rejected as a whole**. The other bills in the request are saved. Rejected bills and their reasons are shown under **Problems** on the settings page.

## 5. Troubleshooting

| Problem | Check |
|---------|-------|
| Always 401 "Invalid key or signature" | Key ID and secret from the same key? Signed `timestamp + "." + body` with the exact bytes sent? Header starts with `sha256=`? Key rotated? |
| 401 "timestamp is too old" | Set the POS clock to internet time. Send the request right after signing |
| Bills rejected: "Branch code ... is not set up" | Add the branch in **Settings > Branches** with the same code |
| Nothing appears in the apps | Results update at the next analysis run (every 15 minutes), or click **Run analysis now** in the app |
| Want to test without real sales | Click **Send test sale**, send `"test": true`, or run `tools/pos_simulator.py` |

More: [ADR 0013](../../docs/decisions/0013-pos-webhook-hmac.md), [api.md](api.md).
