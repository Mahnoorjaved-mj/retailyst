# Core Integrations

Purpose: List the external services the core platform uses and how to set them up.

Full click-by-click steps for every service are in the root [INTEGRATIONS.md](../../INTEGRATIONS.md).

## Services

| Service | Used for | Phase | Env vars |
|---------|----------|-------|----------|
| Neon PostgreSQL | Main database and test database | 1 | `DATABASE_URL`, `TEST_DATABASE_URL` |
| Gmail SMTP or Mailtrap | Emails (invites, password reset) | 2 | `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` |

## Neon PostgreSQL (Phase 1)

1. Create a Neon project called `retailyst`.
2. Copy the connection string into `DATABASE_URL` in `.env`.
3. Create a branch called `test` and copy its connection string into `TEST_DATABASE_URL`.
4. Run `alembic upgrade head`.

Notes:

- A URL starting with `postgresql://` is changed to `postgresql+psycopg://` automatically.
- The free compute sleeps after 5 minutes idle. The first request may take a few seconds.
- Tests delete all data in `TEST_DATABASE_URL`. Never point it at the main branch.

Details: [INTEGRATIONS.md – Neon PostgreSQL](../../INTEGRATIONS.md#neon-postgresql).

## Email (Phase 2)

- Gmail SMTP with an app password, or Mailtrap for testing.
- Exact use (invites, password reset): To be decided in Phase 2.

Details: [INTEGRATIONS.md – Email](../../INTEGRATIONS.md#email-gmail-smtp-or-mailtrap).

## Not an external service

- POS webhook (Phase 3): stores' POS systems call us. Each store gets a secret for HMAC signatures. Secret storage: To be decided in Phase 3.
- GitHub Actions CI uses its own PostgreSQL container. No secrets needed.
