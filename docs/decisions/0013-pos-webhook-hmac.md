# 0013 – POS webhook with HMAC signatures

Date: 2026-12-06
Status: Accepted

## Context

Uploading files is manual. A store's POS should send each sale as it happens. The POS is a machine, not a person, so it cannot log in with a password and tokens. Requests travel over the internet, so we must know they really come from that store and were not changed or replayed. A POS may also send the same bill twice (for example after a network error).

## Decision

| Topic | Choice |
|-------|--------|
| Endpoint | `POST /api/v1/webhooks/pos/sales`, JSON body `{"bills": [...]}`, 1–500 bills, at most 2 MB |
| Keys | A Store Admin creates keys in **Settings > POS webhook** (table `webhook_keys`). Each key belongs to one store. Keys can be revoked |
| Secret | `secret = HMAC-SHA256(WEBHOOK_SIGNING_SECRET, key_id)`. **The secret is never stored**; it is shown once when the key is made |
| Signature | Headers `X-Retailyst-Key`, `X-Retailyst-Timestamp` (Unix seconds), `X-Retailyst-Signature: sha256=` + HMAC-SHA256(secret, `"<timestamp>.<raw body>"`) |
| Replay | The timestamp must be within 5 minutes of server time (`WEBHOOK_MAX_AGE_SECONDS`) |
| Checks | The same row checks as file uploads. A bill with any bad line is rejected as a whole, with reasons |
| Duplicates | The unique key (store, branch, bill number) with `ON CONFLICT DO NOTHING`. A repeated bill is counted as a duplicate, never saved twice |
| Reply | `200 {received, accepted, duplicates, rejected: [{branch_code, bill_no, reasons}]}`. 401 for a bad key, signature or timestamp; 403 if the store is suspended; 422 for a wrong shape; 503 if the server has no master secret |

## Why

- HMAC is the common way webhooks are secured and is easy for any POS vendor to build.
- Signing the timestamp with the body stops old requests from being sent again.
- Deriving the secret means a database leak does not leak working secrets, and we need no extra encryption key.
- Sharing the upload checks and the bill unique key keeps one set of rules for both ways data comes in.

## Consequences

- `WEBHOOK_SIGNING_SECRET` must be set in `.env`. If it changes, every key's secret changes: all POS systems need new secrets.
- The POS clock must be roughly right (within 5 minutes).
- `tools/pos_simulator.py` sends signed demo bills, so the webhook can be tested without a real POS.
- Bills from the webhook have `source = 'webhook'` and no `upload_id`, so deleting an upload never removes them.
