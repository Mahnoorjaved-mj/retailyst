# 0013 – POS webhook with HMAC signatures

Date: 2026-12-06
Status: Accepted

## Context

Uploading files is manual. A store's POS should send each sale as it happens. The POS is a machine, not a person, so it cannot log in with a password. Requests travel over the internet, so we must know they come from that store and were not changed or replayed. A POS may send the same bill twice (for example after a network error). The reply must be fast, and a failed load must not lose the sale.

## Decision

| Topic | Choice |
|-------|--------|
| Endpoint | `POST /api/v1/ingest/sales`, JSON `{"bills": [...]}`, 1–500 bills, at most 1 MB |
| Key | One active key per store (table `webhook_keys`), made on **Settings > POS webhook**. **Rotate key** makes a new key and the old one stops working at once |
| Secret | `secret = HMAC-SHA256(WEBHOOK_SIGNING_SECRET, key_id)`. **Neither the secret nor a hash of it is stored**; it is shown once |
| Store | Found from the `X-Retailyst-Key-Id` header, never from the body |
| Signature | `X-Retailyst-Signature: sha256=` + HMAC-SHA256(secret, `"<timestamp>.<raw body>"`), compared in constant time |
| Replay | `X-Retailyst-Timestamp` (Unix seconds) must be within 5 minutes. The timestamp is **inside** the signature |
| Fast reply | Check signature and shape, save the raw request in `webhook_events`, reply **202**, load in the background |
| Duplicates | If every bill is already saved: **200** `{"duplicate": true}`. When loading, the bills unique key (store, branch, bill number) with `ON CONFLICT DO NOTHING` saves each bill once |
| Checks | The Data Hub code (`validate_sales`, `insert_bills`): same rules as file uploads. A bad bill is rejected as a whole, with reasons |
| Failures | An unexpected error sets the event to `failed` with the error text. **Retry** on the settings page. The scheduler also loads events still `queued` after 1 minute |
| Limits | 1 MB per request; 120 requests per store per minute, counted in `webhook_events` (no Redis); **429** with `Retry-After: 60` |
| Test sale | `"test": true` (or the **Send test sale** button) runs every check but saves nothing |

## Why

- HMAC is the common way to secure webhooks, and any POS company can build it (examples in `core/docs/pos-webhook.md`).
- **The timestamp is signed** together with the body. If only the body were signed, an attacker could resend an old request with a new timestamp, so the 5-minute rule would not stop replays.
- **The secret is derived, not stored.** A stored hash cannot be used to check an HMAC (the server needs the secret itself). Deriving it means a database leak gives away no working secrets, and no extra encryption key is needed.
- Saving the event first keeps the reply fast and never loses a sale: a failed load can be retried.
- Reusing the upload code means one set of rules for both ways data comes in.

## Consequences

- `WEBHOOK_SIGNING_SECRET` must be set in `.env`. If it changes, every key's secret changes: stores must rotate their keys.
- The POS clock must be roughly right (within 5 minutes).
- `webhook_events` keeps raw requests. To be decided before deployment: delete events older than 90 days.
- Bills from the webhook have `source = 'webhook'` and no `upload_id`, so deleting an upload never removes them.
- New sales mark the store's app results as stale (ADR 0014).
