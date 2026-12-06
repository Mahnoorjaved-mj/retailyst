# Integrations

Purpose: List every external service Retailyst uses, with click-by-click setup steps, the values to copy and where to put them.

## Summary

| Service | Used for | Needed in phase | Status | Env vars |
|---------|----------|-----------------|--------|----------|
| Neon PostgreSQL | Main and test database | Phase 1 (now) | ☐ | `DATABASE_URL`, `TEST_DATABASE_URL` |
| GitHub Actions | CI checks on every pull request | Phase 1 (now) | ☑ (automatic) | None |
| Gmail SMTP or Mailtrap | Invite and password reset emails (optional in development) | Phase 2 | ☐ | `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `FRONTEND_URL` |
| POS webhook (our own, no outside service) | Live sales from a store's POS | Phase 3 | ☐ | `WEBHOOK_SIGNING_SECRET`, `WEBHOOK_MAX_AGE_SECONDS` |
| Google AI Studio (Gemini) | Main LLM for AI Assistant | Phase 5 | ☐ | `GEMINI_API_KEY` |
| Groq | Fallback LLM for AI Assistant | Phase 5 | ☐ | `GROQ_API_KEY` |
| Meta WhatsApp Cloud API | Daily brief and alerts on WhatsApp | FYP-2 | ☐ | `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_VERIFY_TOKEN` |
| Free hosting (Vercel/Netlify + Render/Koyeb) | Public deployment | July 2027 | ☐ | To be decided in July 2027 |

Tick the status box (☑) when the service is set up and working for the team.

All values go in `.env` at the repo root. Never commit `.env`. Start from `.env.example`:

```powershell
Copy-Item .env.example .env
```

## Neon PostgreSQL

Needed now (Phase 1). Free plan.

### Create the project

1. Go to neon.tech and click **Sign up**. Choose **Continue with GitHub**.
2. Click **New project** (or fill the first-project form).
3. Project name: `retailyst`.
4. Region: the closest one, e.g. **AWS Asia Pacific (Singapore)**.
5. Database name: `retailyst`.
6. Click **Create project**.

### Copy the main connection string

1. On the project dashboard, click **Connect**.
2. Branch: `main`. Database: `retailyst`.
3. In the connection string options, choose **psycopg** (or the plain connection string).
4. Click **Copy**.
5. Paste it into `.env` as `DATABASE_URL`.

Keep `sslmode=require` at the end. A URL starting with `postgresql://` is changed to `postgresql+psycopg://` automatically.

### Create the test branch

1. In the left menu, click **Branches**.
2. Click **New branch**.
3. Name: `test`. Parent: `main`.
4. Click **Create**.
5. Click **Connect**, select branch `test`, database `retailyst`, and copy the string.
6. Paste it into `.env` as `TEST_DATABASE_URL`.

**Tests delete all data in `TEST_DATABASE_URL`. Never paste the main branch URL there.**

### Check it works

```powershell
alembic upgrade head
uvicorn core.backend.main:app --reload
```

Open http://localhost:8000/api/v1/health. `database` should be ok.

### Free plan notes

- Storage is limited (about 0.5 GB per project). Check the current free limits on the Neon pricing page.
- Compute sleeps after 5 minutes idle.
- The first request after sleep may take a few seconds. The backend uses `pool_pre_ping` to handle this.

## GitHub Actions

Nothing to do. CI runs automatically from `.github/workflows/ci.yml` on every push and pull request.

- CI uses its own `postgres:16` service container, not Neon.
- No secrets are needed.
- Checks: Ruff, pytest, ESLint, Vitest, `npm run build`.

## Email (Gmail SMTP or Mailtrap)

Needed in Phase 2. Pick one.

### Without email (development)

Email is **optional** in development. Leave `SMTP_HOST` empty in `.env`. The backend then prints every email (invite and password reset links) in the terminal where `uvicorn` runs. Copy the link from there.

`FRONTEND_URL` (default `http://localhost:5173`) is the start of every link in these emails.

### Option A: Gmail SMTP with an app password

1. Sign in to the Google account that will send emails.
2. Go to **Google Account → Security**.
3. Turn on **2-Step Verification** (required for app passwords).
4. Search for **App passwords** in the account settings and open it.
5. App name: `retailyst`. Click **Create**.
6. Copy the 16-character password (shown once).
7. Fill `.env`:

| Variable | Value |
|----------|-------|
| `SMTP_HOST` | `smtp.gmail.com` |
| `SMTP_PORT` | `587` |
| `SMTP_USER` | The Gmail address |
| `SMTP_PASSWORD` | The 16-character app password |
| `SMTP_FROM` | The Gmail address (or `Retailyst <address>`) |

### Option B: Mailtrap (testing only, emails do not reach real inboxes)

1. Go to mailtrap.io and sign up.
2. Open **Email Testing → Inboxes** and click your inbox.
3. Open the **SMTP Settings** (or **Integration**) tab.
4. Copy host, port, username and password into `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`.
5. Set `SMTP_FROM` to any address, e.g. `noreply@retailyst.test`.

## Google AI Studio (Gemini)

Needed in Phase 5.

1. Go to aistudio.google.com and sign in with a Google account.
2. Click **Get API key**.
3. Click **Create API key**. Pick or create a Google Cloud project when asked.
4. Copy the key.
5. Paste it into `.env` as `GEMINI_API_KEY`.

Free limits (requests per minute and per day) can change. Check them in AI Studio.

## Groq

Needed in Phase 5.

1. Go to console.groq.com and sign in (Google or GitHub).
2. Click **API Keys** in the menu.
3. Click **Create API Key**. Name: `retailyst`.
4. Copy the key (shown once).
5. Paste it into `.env` as `GROQ_API_KEY`.

## Meta WhatsApp Cloud API (test number)

Needed in FYP-2.

1. Go to developers.facebook.com and log in with a Facebook account.
2. Click **My Apps → Create App**.
3. Choose the WhatsApp use case (business type) and finish the form.
4. In the app dashboard, add the **WhatsApp** product.
5. Open **WhatsApp → API Setup**.
6. Meta gives a free **test phone number**. Copy the **Phone number ID** into `WHATSAPP_PHONE_NUMBER_ID`.
7. Copy the **Temporary access token** into `WHATSAPP_TOKEN`. It expires after about 24 hours. A long-lived token: To be decided in FYP-2.
8. Under **To**, add your own phone number and confirm it with the code Meta sends.
9. Make up a secret string and put it in `WHATSAPP_VERIFY_TOKEN`.
10. Later, in **WhatsApp → Configuration → Webhook**, enter our callback URL and the same verify token.

The webhook needs a public URL. How we expose it: To be decided in FYP-2.

## Free hosting

Needed in July 2027. Exact providers: To be decided in July 2027.

| Part | Options | Outline |
|------|---------|---------|
| Frontend | Vercel or Netlify | Sign in with GitHub, import the repo, build with `npm run build`, set `VITE_API_URL` to the backend URL. |
| Backend | Render or Koyeb | Sign in with GitHub, create a web service from the repo, install with `pip install -r requirements/base.txt`, start with `uvicorn core.backend.main:app --host 0.0.0.0 --port <port>`, copy all backend env vars. |
| Database | Neon | Already in the cloud. Use the main branch URL. |

Before going live: set `ENV=production`, set real `CORS_ORIGINS`, and review token storage (see [core decisions](core/docs/decisions.md)).

---

**Whenever code needs a new external service or env var, add it here and to .env.example.**

## POS webhook (Phase 3)

No outside account is needed. The webhook is part of Retailyst.

1. Make a long random master secret:
   ```powershell
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```
2. Put it in `.env` as `WEBHOOK_SIGNING_SECRET=...` and restart the backend. Never commit it.
3. Log in as a Store Admin. Open **Settings > POS webhook**, type a name and click **Create key**.
4. Copy the **Key ID** and the **Secret** (shown once) and give them to the company that runs the store's POS, with the endpoint `/api/v1/webhooks/pos/sales`. Signing rules: [ADR 0013](docs/decisions/0013-pos-webhook-hmac.md).
5. Test without a real POS:
   ```powershell
   python tools/pos_simulator.py --key-id <key id> --secret <secret> --bills 20 --resend 3 --bad-signature
   ```

If `WEBHOOK_SIGNING_SECRET` changes, every key's secret changes. Create new keys afterwards.
