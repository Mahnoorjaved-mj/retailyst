# Integrations

Purpose: the one guide for everything a person must set up by hand for FYP-1: accounts, keys, `.env` values, datasets, the demo store and the evaluations. Click-by-click steps, Windows PowerShell commands.

Never put real keys or passwords in any file except your own `.env` (it is git-ignored).

## FYP-1 setup checklist

Do these in order on a new PC. Status = the team's status on 7 Dec 2026.

| # | Step | Status | Time | Section |
|---|------|--------|------|---------|
| 1 | Install the tools: Git, Python 3.12, Node.js LTS, VS Code | ☑ | 30–60 min | [Setup guide](docs/setup.md#prerequisites) |
| 2 | Neon database (main database + test database) | ☑ | 10 min | [Neon PostgreSQL](#neon-postgresql) |
| 3 | Copy `.env.example` to `.env` and fill it in | ☑ | 10 min | [The .env file](#the-env-file) |
| 4 | Install packages, run migrations, start backend and frontend | ☑ | 15 min | [Install and run](#install-and-run) |
| 5 | Gemini API key (main AI) | ☐ | 5 min | [Google AI Studio (Gemini)](#google-ai-studio-gemini) |
| 6 | Groq API key (backup AI) | ☐ | 5 min | [Groq](#groq) |
| 7 | Email (optional for FYP-1) | ☐ (optional) | 10 min | [Email](#email-gmail-smtp-or-mailtrap) |
| 8 | Download the datasets | ☐ | 30–60 min (about 1.5 GB) | [Datasets](#datasets) |
| 9 | Build the demo store (`setup_demo.py`) | ☑ | 5 min | [Demo store](#demo-store) |
| 10 | Run the evaluations (Assortment, Stock, Pricing, AI Assistant) | Demo data ☑, public datasets ☐, AI Assistant ☐ | 1–60 min each | [Evaluations](#evaluations) |
| 11 | Before the demo: the checklist in the demo script | ☐ | 15 min | [Demo script](docs/fyp1/demo-script.md#before-the-demo-15-minutes-before) |

Tick a box (☑) in your copy when the step works on your PC.

## Summary of services

| Service | Used for | Needed for | Status | Env vars |
|---------|----------|------------|--------|----------|
| Neon PostgreSQL | Main and test database | FYP-1 | ☑ Done: all 257 backend tests passed on Neon | `DATABASE_URL`, `TEST_DATABASE_URL` |
| GitHub Actions | CI checks on every push | FYP-1 | ☑ Automatic | None |
| Google AI Studio (Gemini) | Main LLM of the AI Assistant | FYP-1 | ☐ Not done yet | `GEMINI_API_KEY`, `GEMINI_MODEL`, `LLM_PROVIDER`, `LLM_TIMEOUT_SECONDS`, `ASSISTANT_MONTHLY_QUESTIONS` |
| Groq | Backup LLM of the AI Assistant | FYP-1 | ☐ Not done yet | `GROQ_API_KEY`, `GROQ_MODEL` |
| Gmail SMTP or Mailtrap | Invite and password reset emails | Optional in FYP-1 | ☐ Optional (emails are printed in the backend terminal) | `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `FRONTEND_URL` |
| POS webhook (our own, no outside service) | Live sales from a store's POS | FYP-1 | ☑ Built in (needs only a secret) | `WEBHOOK_SIGNING_SECRET`, `WEBHOOK_MAX_AGE_SECONDS` |
| Public datasets (Kaggle, UCI, dunnhumby) | Evaluations on real data | FYP-1 (evaluation) | ☐ Not downloaded yet | None |
| Meta WhatsApp Cloud API | Daily brief and alerts | FYP-2, not needed now | ☐ | `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_VERIFY_TOKEN` |
| Free hosting | Public deployment | FYP-2, not needed now | ☐ | To be decided in July 2027 |

## Neon PostgreSQL

**What it is for:** the cloud PostgreSQL database. One database for the app (`retailyst`) and one for tests (`retailyst_test`).

**Needed for FYP-1:** yes. **Status:** done.

### Steps

1. Open https://console.neon.tech and click **Sign up**. Choose **Continue with GitHub** (or Google).
2. Click **New project** (or fill the first-project form).
3. Project name: `retailyst`. Postgres version: the default.
4. Region: the closest one, e.g. **AWS Asia Pacific (Singapore)**. (Our current project is in US East (Ohio); every query from Pakistan is slower, see PROGRESS.md question 12.)
5. Database name: `retailyst`. Click **Create project**.
6. On the dashboard click **Connect**. Branch `main`, database `retailyst`. Click **Copy** next to the connection string. This is `DATABASE_URL`.
7. Make the test database: in the left menu open **Databases** (on the `main` branch), click **New database**, name `retailyst_test`, owner: the same role. Click **Create**.
8. Click **Connect** again, pick database `retailyst_test`, and copy the string. This is `TEST_DATABASE_URL`.

Another way for step 7–8: create a branch `test` (**Branches → New branch**, parent `main`) and copy its connection string. Both work; the team uses the separate `retailyst_test` database.

**Tests delete all data in `TEST_DATABASE_URL`. Never paste the main database URL there.**

### What to put in `.env`

| Variable | Value | Example (fake) |
|----------|-------|----------------|
| `DATABASE_URL` | Connection string of database `retailyst` | `postgresql://user:pass@ep-xxx.aws.neon.tech/retailyst?sslmode=require` |
| `TEST_DATABASE_URL` | Connection string of database `retailyst_test` | `postgresql://user:pass@ep-xxx.aws.neon.tech/retailyst_test?sslmode=require` |

Keep `?sslmode=require` at the end. A URL starting with `postgresql://` is changed to `postgresql+psycopg://` automatically.

### How to check it works

```powershell
alembic upgrade head
alembic current
```

Expected: the last line is `0011 (head)`. Then start the backend (`uvicorn core.backend.main:app --reload`) and open http://localhost:8000/api/v1/health. Expected:

```json
{"status": "ok", "app": "retailyst", "version": "0.1.0", "database": "ok"}
```

### Common problems and fixes

| Problem | Fix |
|---------|-----|
| `password authentication failed` | Copy the connection string again (**Connect → Copy**). If you reset the role password, every old string stops working |
| First request takes 5–10 s or times out | The database was asleep (free plan). Try again; the backend reconnects by itself |
| `SSL connection is required` | Add `?sslmode=require` at the end of the URL |
| `database "retailyst_test" does not exist` | Do step 7 above |
| Tests skipped with "TEST_DATABASE_URL is not set" | Fill `TEST_DATABASE_URL` in `.env` |
| Everything is slow | The project region is far away. A new project in Singapore helps (copy both URLs again) |

### Free plan limits

Storage, compute hours and branches are limited; the database sleeps after about 5 minutes without queries. Check the current numbers on https://neon.com/pricing. Our demo store with 6 months of sales fits easily.

## The .env file

**What it is for:** all settings and secrets of your PC. It is git-ignored; `.env.example` is the template in Git.

```powershell
Copy-Item .env.example .env
notepad .env
```

| Variable | Where the value comes from | Needed for FYP-1 |
|----------|----------------------------|------------------|
| `ENV` | `development` | Yes |
| `DATABASE_URL`, `TEST_DATABASE_URL` | [Neon PostgreSQL](#neon-postgresql) | Yes |
| `JWT_SECRET` | Make one: `python -c "import secrets; print(secrets.token_urlsafe(48))"` | Yes |
| `JWT_ACCESS_MINUTES`, `JWT_REFRESH_DAYS`, `REFRESH_REUSE_GRACE_SECONDS` | Keep the defaults | No |
| `LOGIN_MAX_FAILED_PER_EMAIL`, `LOGIN_MAX_FAILED_PER_IP`, `LOGIN_WINDOW_MINUTES` | Keep the defaults | No |
| `UPLOAD_FILE_KEEP_DAYS` | Keep the default (7) | No |
| `CORS_ORIGINS` | `http://localhost:5173` | Yes |
| `SUPER_ADMIN_EMAIL`, `SUPER_ADMIN_PASSWORD` | Your choice (the first login). Use a strong password | Yes |
| `FRONTEND_URL` | `http://localhost:5173` (start of the links in emails) | Yes |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` | [Email](#email-gmail-smtp-or-mailtrap); leave `SMTP_HOST` empty to print emails in the terminal | Optional |
| `WEBHOOK_SIGNING_SECRET` | Make one: `python -c "import secrets; print(secrets.token_urlsafe(48))"` | Yes |
| `WEBHOOK_MAX_AGE_SECONDS` | Keep the default (300) | No |
| `LLM_PROVIDER`, `GEMINI_API_KEY`, `GEMINI_MODEL` | [Google AI Studio (Gemini)](#google-ai-studio-gemini) | Yes (for the AI Assistant) |
| `GROQ_API_KEY`, `GROQ_MODEL` | [Groq](#groq) | Yes (backup) |
| `LLM_TIMEOUT_SECONDS`, `ASSISTANT_MONTHLY_QUESTIONS` | Keep the defaults (30, 300) | No |
| `VITE_API_URL` | `http://localhost:8000` | Yes |

After changing `.env`, restart the backend.

## Install and run

Full steps and troubleshooting: [docs/setup.md](docs/setup.md#2-install-and-run). Short version (PowerShell, repo root):

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements/dev.txt
npm install
alembic upgrade head
python -m core.scripts.seed_super_admin
uvicorn core.backend.main:app --reload      # terminal 1
npm run dev                                  # terminal 2 (activate the venv there too)
```

**Check:** open http://localhost:5173 and log in with `SUPER_ADMIN_EMAIL` and `SUPER_ADMIN_PASSWORD`.

## Google AI Studio (Gemini)

**What it is for:** the main LLM of the AI Assistant. It reads the question, chooses our read-only tools and writes the answer. All numbers come from our tools, never from the model.

**Needed for FYP-1:** yes, for the AI Assistant demo and its evaluation. Without a key the chat page says "not set up" (nothing crashes). **Status:** not done yet. Free key, no card needed.

### Steps

1. Open https://aistudio.google.com/app/apikey and sign in with a Google account.
2. Accept the terms if asked.
3. Click **Create API key**. Pick or create a Google Cloud project when asked (the default one is fine).
4. Copy the key (it starts with `AIza`). Keep it secret; anyone with it can use your quota.
5. Check the model name: open https://ai.google.dev/gemini-api/docs/models (on 7 Dec 2026 it opens https://aistudio.google.com/docs/models). The model in `GEMINI_MODEL` must be listed, support **function calling** and be on the free tier. If `gemini-2.5-flash` is no longer listed, use the current Flash model name.

### What to put in `.env`

| Variable | Value |
|----------|-------|
| `GEMINI_API_KEY` | The key from step 4 |
| `GEMINI_MODEL` | `gemini-2.5-flash` (or the current Flash model from step 5) |
| `LLM_PROVIDER` | `gemini` (Gemini first, Groq as backup) |

The key is sent in the `x-goog-api-key` header, never in the URL.

### How to check it works

```powershell
python tools/check_llm.py --only gemini
```

Expected (the reply text can differ a little):

```text
gemini (gemini-2.5-flash)
  1. Plain message: OK, reply: 'Retailyst check OK'
  2. Tool calling: OK, the model asked for sales_summary({'branch_code': 'BR01', 'day': 'yesterday'})

gemini  OK
```

Then in the app: log in as the demo Store Admin, open **AI Assistant** and ask "What were my sales last week?".

### Common problems and fixes

| Problem | Fix |
|---------|-----|
| `API key not valid` | Copy the key again; no spaces or quotes around it in `.env` |
| `models/... is not found` (404) | The model was retired: put a current Flash model in `GEMINI_MODEL` (step 5) |
| `rate_limit` (429) | Free-tier limit reached: wait a minute, or the AI Assistant switches to Groq by itself |
| `2. Tool calling: FAILED` | The model does not support function calling: pick another model from the list |
| Chat says "not set up" | No key in `.env`, or the backend was not restarted |
| Not available in your country / account | Try another Google account, or use Groq as the main provider (`LLM_PROVIDER=groq`) |

### Free plan limits

Limits are per model: requests per minute, requests per day and tokens per minute. Check them at https://ai.google.dev/gemini-api/docs/rate-limits or in AI Studio under **Usage**. One AI Assistant question uses 2 to 6 requests (one per tool round).

**Privacy:** on free tiers the provider may use what we send to improve its products, so send only demo or public data. Retailyst sends the question and small tool results (no raw tables), but these can still contain product names and sales numbers.

## Groq

**What it is for:** the backup LLM. Used when Gemini hits its limit, times out or is down, or as the main one with `LLM_PROVIDER=groq`.

**Needed for FYP-1:** yes (backup for the demo). **Status:** not done yet. Free key, no card needed.

### Steps

1. Open https://console.groq.com/keys and sign in (Google or GitHub).
2. Click **Create API Key**. Name: `retailyst`. Click **Submit**.
3. Copy the key (it starts with `gsk_`). It is shown only once.
4. Check the model name: open https://console.groq.com/docs/models. The model in `GROQ_MODEL` must be listed and support **tool use**. If `llama-3.3-70b-versatile` is no longer listed, pick a current model that supports tool use.

### What to put in `.env`

| Variable | Value |
|----------|-------|
| `GROQ_API_KEY` | The key from step 3 |
| `GROQ_MODEL` | `llama-3.3-70b-versatile` (or the current model from step 4) |

### How to check it works

```powershell
python tools/check_llm.py --only groq
```

Expected: the same two lines as for Gemini, ending with `groq     OK`. Check both at once with `python tools/check_llm.py`.

### Common problems and fixes

| Problem | Fix |
|---------|-----|
| `Invalid API Key` (401) | Make a new key; the old one cannot be shown again |
| `model ... has been decommissioned` or not found (404) | Put a current tool-use model in `GROQ_MODEL` (step 4) |
| `rate_limit` (429) | Free-tier limit: wait a minute |
| `2. Tool calling: FAILED` | Pick a model that supports tool use |

### Free plan limits

Requests per minute, requests per day and tokens per minute, per model: https://console.groq.com/docs/rate-limits (or **Settings → Limits** in the console).

**Privacy:** on free tiers the provider may use what we send to improve its products, so send only demo or public data.

### Other AI Assistant settings

| Variable | Default | What it does |
|----------|---------|--------------|
| `LLM_PROVIDER` | `gemini` | Which provider is tried first (`gemini` or `groq`) |
| `LLM_TIMEOUT_SECONDS` | `30` | After this many seconds a provider counts as timed out and the other one is tried once |
| `ASSISTANT_MONTHLY_QUESTIONS` | `300` | Answered questions per store per month. A store can get its own number in the `assistant_settings` table |

## Email (Gmail SMTP or Mailtrap)

**What it is for:** invite emails for new users and password reset emails.

**Needed for FYP-1:** optional. Without email settings the backend prints every email (with the link) in the terminal where `uvicorn` runs; copy the link from there. **Status:** not set up (printing is enough for the demo).

### Steps: Option A, Gmail with an app password (real emails)

1. Sign in to the Google account that will send the emails.
2. Turn on **2-Step Verification** (Google Account → Security). App passwords need it.
3. Open https://myaccount.google.com/apppasswords.
4. App name: `retailyst`. Click **Create**.
5. Copy the 16-character password (shown once).

### Steps: Option B, Mailtrap (test inbox, emails never reach real people)

1. Open https://mailtrap.io and sign up.
2. Open **Email Testing → Inboxes** and click your inbox.
3. Open the **SMTP Settings** (or **Integration**) tab and copy host, port, username and password.

### What to put in `.env`

| Variable | Gmail | Mailtrap |
|----------|-------|----------|
| `SMTP_HOST` | `smtp.gmail.com` | Host from Mailtrap |
| `SMTP_PORT` | `587` | Port from Mailtrap (e.g. `2525`) |
| `SMTP_USER` | The Gmail address | Username from Mailtrap |
| `SMTP_PASSWORD` | The 16-character app password | Password from Mailtrap |
| `SMTP_FROM` | The Gmail address, or `Retailyst <address>` | Any address, e.g. `noreply@retailyst.test` |

Leave `SMTP_HOST` empty to go back to printing emails in the terminal.

### How to check it works

Restart the backend. Log in as Store Admin, open **Settings → Users → Invite user** and invite your own address. The email arrives in your inbox (Gmail) or in the Mailtrap inbox, with a link that starts with `FRONTEND_URL`.

### Common problems and fixes

| Problem | Fix |
|---------|-----|
| `Username and Password not accepted` (Gmail) | Use the app password, not your normal password; 2-Step Verification must be on |
| App passwords page says "not available" | 2-Step Verification is off, or the account is a work/school account that blocks it: use Mailtrap |
| Email not received | Check spam; check the backend terminal for an SMTP error |
| Link opens the wrong address | Fix `FRONTEND_URL` |

### Free plan limits

Gmail: a daily sending limit (about 500 emails a day for a normal account). Mailtrap: a monthly number of test emails on the free plan (see the Mailtrap pricing page).

## Datasets

**What they are for:** evaluating the models on real public data (FYP-1 report). Without them every evaluation uses the Retailyst demo data (synthetic, so the results are optimistic).

**Needed for FYP-1:** yes, for the evaluation chapter. **Status:** not downloaded yet.

| Dataset | Used by | Size | Download | Put files in |
|---------|---------|------|----------|--------------|
| Instacart Market Basket Analysis (about 3 million orders) | Assortment | about 200 MB zip, 700 MB unzipped | [Kaggle](https://www.kaggle.com/competitions/instacart-market-basket-analysis/data) (see the note below) | `ml/data/instacart/` |
| M5 Forecasting – Accuracy (Walmart, 3,049 products in 10 stores, 1,941 days) | Stock | about 450 MB unzipped | [Kaggle](https://www.kaggle.com/competitions/m5-forecasting-accuracy/data) | `ml/data/m5/` |
| UCI Online Retail II (about 1 million bill lines, 2009–2011) | Assortment (second test) | about 45 MB | [UCI](https://archive.ics.uci.edu/dataset/502/online+retail+ii) | `ml/data/online_retail_ii/` |
| dunnhumby – The Complete Journey (2,500 households, 2 years, prices and promotions) | Pricing | zip, size shown on the download page | [dunnhumby](https://www.dunnhumby.com/source-files/) | `ml/data/dunnhumby/` |

**Never commit dataset files.** `ml/data/` is git-ignored (only its README is in Git).

### Kaggle account (Instacart and M5)

1. Open https://www.kaggle.com and click **Register** (free; Google sign-in works). Verify your phone number if Kaggle asks (needed for competition downloads).
2. Open the competition page, then **accept the competition rules**: click **Late Submission** (or **Join Competition**) and **I Understand and Accept**. Without this the download is blocked (error 403).
3. Open the **Data** tab and click **Download All** at the bottom.

**Instacart link note (checked 7 Dec 2026):** the official competition page returned "page not found" (404). The same files are on Kaggle Datasets as a community copy: https://www.kaggle.com/datasets/psparks/instacart-market-basket-analysis (207 MB, uploaded 2017). Use it if the competition page is still missing. Instacart released the data for non-commercial research; use it only for this project.

Optional, the Kaggle command line:

```powershell
pip install kaggle
# Kaggle → your picture → Settings → API → Create New Token. It downloads kaggle.json.
New-Item -ItemType Directory -Force "$env:USERPROFILE\.kaggle"
Move-Item "$env:USERPROFILE\Downloads\kaggle.json" "$env:USERPROFILE\.kaggle\"
kaggle competitions download -c m5-forecasting-accuracy -p ml/data/m5
kaggle competitions download -c instacart-market-basket-analysis -p ml/data/instacart
# If the Instacart competition is still missing, use the community copy:
kaggle datasets download -d psparks/instacart-market-basket-analysis -p ml/data/instacart
```

`kaggle.json` is a secret: never put it in the repo.

### Instacart Market Basket Analysis

- **What it is:** 3 million+ grocery orders from 200,000+ Instacart users, about 50,000 products.
- **Download:** https://www.kaggle.com/competitions/instacart-market-basket-analysis/data (community copy: https://www.kaggle.com/datasets/psparks/instacart-market-basket-analysis)
- **Licence / terms:** released by Instacart for non-commercial research; Kaggle's rules apply to the download.
- **Files to download:** the whole zip. The evaluation needs `order_products__prior.csv` and `products.csv`.
- **Steps:** download, then unzip into `ml/data/instacart/`. Some copies have one zip per file inside: unzip those too.

```powershell
Expand-Archive "$env:USERPROFILE\Downloads\instacart-market-basket-analysis.zip" ml\data\instacart -Force
Get-ChildItem ml\data\instacart\*.zip | ForEach-Object { Expand-Archive $_.FullName ml\data\instacart -Force }
```

### M5 Forecasting – Accuracy

- **What it is:** daily unit sales of 3,049 Walmart products in 10 stores (3 US states) over 1,941 days, with prices and a calendar.
- **Download:** https://www.kaggle.com/competitions/m5-forecasting-accuracy/data
- **Licence / terms:** Kaggle competition rules (accept them first; research use).
- **Files to download:** `sales_train_evaluation.csv` (or `sales_train_validation.csv`), `calendar.csv`, `sell_prices.csv`. `sample_submission.csv` is not needed.

```powershell
Expand-Archive "$env:USERPROFILE\Downloads\m5-forecasting-accuracy.zip" ml\data\m5 -Force
```

### UCI Online Retail II

- **What it is:** all bill lines of a UK online gift shop, Dec 2009 – Dec 2011 (about 1 million lines, two Excel sheets).
- **Licence:** CC BY 4.0 (cite the UCI page in the report).
- **Steps:** open https://archive.ics.uci.edu/dataset/502/online+retail+ii and click **Download** (no account needed). Unzip and keep `online_retail_II.xlsx`. Both sheets (2009–2010 and 2010–2011) are read.

```powershell
Expand-Archive "$env:USERPROFILE\Downloads\online+retail+ii.zip" ml\data\online_retail_ii -Force
```

The old folder name `ml/data/online_retail/` still works.

### dunnhumby – The Complete Journey

- **What it is:** two years of shopping by 2,500 households at one retailer, with prices, discounts and promotions.
- **Licence / terms:** free; dunnhumby's terms are shown on the download form (research and teaching use).
- **Steps:** open https://www.dunnhumby.com/source-files/, find **The Complete Journey**, fill the short form (name, email, organisation: MAJU) and download the zip. Unzip and keep at least `transaction_data.csv` and `product.csv`.

```powershell
# Use the name of the zip you downloaded:
Expand-Archive "$env:USERPROFILE\Downloads\<the Complete Journey zip>.zip" ml\data\dunnhumby -Force
```

If the files land in a sub-folder, move the CSV files up into `ml\data\dunnhumby\`.

### Expected folders after the download

```text
ml/data/
  demo/                 sales.csv, products.csv, stock.csv, cost_changes.csv, summary.json  (python tools/make_demo_data.py)
  instacart/            order_products__prior.csv, order_products__train.csv, orders.csv,
                        products.csv, aisles.csv, departments.csv
  m5/                   sales_train_evaluation.csv, sales_train_validation.csv, calendar.csv,
                        sell_prices.csv
  online_retail_ii/     online_retail_II.xlsx
  dunnhumby/            transaction_data.csv, product.csv (+ other files, not needed)
```

### How to check it works

```powershell
python ml/eval/check_datasets.py
```

Expected when everything is in place: `[FOUND  ]` for each dataset with its file sizes and the command to run, and at the end `4 of 4 public datasets found.` Missing files are listed by name.

### Common problems and fixes

| Problem | Fix |
|---------|-----|
| Kaggle download gives 403 | Accept the competition rules first (Late Submission / Join) and verify your phone |
| `kaggle` says 401 | `kaggle.json` is not in `%USERPROFILE%\.kaggle\`, or the token was replaced: make a new one |
| `check_datasets.py` says missing but the files are there | They are in a sub-folder: move the files into the folder shown |
| Evaluation runs out of memory | Use the smaller options below (`--max-bills`, `--max-products`, one M5 store and category) |

## Demo store

**What it is for:** the store "Al-Noor Mart" (3 branches, 300 products, 6 months of sales) used for the demo, the screenshots and the AI Assistant evaluation.

```powershell
python tools/make_demo_data.py      # once: writes ml/data/demo/
python tools/setup_demo.py          # resets Al-Noor Mart in DATABASE_URL and runs every app
```

**Check:** it ends with `Done in ... s` and prints the demo logins (Store Admin and the Gulshan branch manager). On Neon from Pakistan it takes about 4–5 minutes (measured 4.4 minutes on 7 Dec 2026: Stock is the slowest step, about 2 minutes).

## Evaluations

Run from the repo root with the venv active. Each script picks the public dataset when it is there, otherwise the demo data, and prints which one it used. Times: team laptop (4 cores, 8 GB), 7 Dec 2026.

| App | Data | Time | Results written to |
|-----|------|------|--------------------|
| Assortment | Instacart | Not measured yet (minutes; use a smaller `--max-bills` with little memory) | `assortment_app/docs/results.md`, `model_runs` |
| Assortment (second test) | Online Retail II | Not measured yet | same |
| Assortment | Demo data | 10 s | same |
| Stock | M5 (one store, one category, about 560 items) | Not measured yet | `stock_app/docs/results.md`, `model_runs` |
| Stock | Demo data | about 4 minutes (models 0.4 + 142 + 80 s) | same |
| Pricing | dunnhumby (or the demo data) | Demo data 14 s; dunnhumby not measured yet | `pricing_app/docs/results.md`, `model_runs` |
| AI Assistant | 25 questions on the demo store (needs a key and `setup_demo.py` first) | Not measured yet (4 s pause between questions for free-tier limits) | `assistant_app/docs/results.md`, `model_runs` |

The commands, in the same order:

```powershell
python ml/eval/assortment_eval.py --dataset instacart --min-support 0.001
python ml/eval/assortment_eval.py --dataset online_retail_ii
python ml/eval/assortment_eval.py --dataset demo
python ml/eval/stock_eval.py --dataset m5 --m5-store CA_1 --m5-category HOBBIES
python ml/eval/stock_eval.py --dataset demo
python ml/eval/pricing_eval.py --max-products 3000
python ml/eval/assistant_eval.py
```

`--no-db` skips saving to the `model_runs` table. Every script rewrites its app's `results.md`.

After new results: copy the new numbers into [docs/fyp1/results.md](docs/fyp1/results.md), run `python tools/build_docs_pdf.py` and commit `docs/pdf/` (the FYP-1 report PDF picks them up).

## Before the demo

Follow the checklist in [docs/fyp1/demo-script.md](docs/fyp1/demo-script.md#before-the-demo-15-minutes-before): wake the database, start both servers, have the POS key and simulator command ready, check the AI key with `python tools/check_llm.py`.

## POS webhook

**What it is for:** live sales from a store's POS. Part of Retailyst; no outside account.

**Needed for FYP-1:** yes (demo step 5). **Status:** built in.

1. `WEBHOOK_SIGNING_SECRET` in `.env` is a long random value (`python -c "import secrets; print(secrets.token_urlsafe(48))"`). Restart the backend after changing it. Never commit it.
2. Log in as a Store Admin. Open **Settings → POS webhook** and click **Create key**.
3. Copy the **Endpoint**, **Key ID** and **Secret** (shown once). For a real store, give them to the POS company with the guide [core/docs/pos-webhook.md](core/docs/pos-webhook.md).

**Check:** click **Send test sale**, or run the simulator:

```powershell
python tools/pos_simulator.py --store-key-id <key id> --secret <secret> --count 20 --duplicate 3 --bad 2
```

The settings page shows **Connected**, the last sale and 2 problems.

**Common problems:** 401 = wrong or rotated key (copy the new Key ID and Secret); "Cannot reach" = backend not running. If `WEBHOOK_SIGNING_SECRET` changes, every key's secret changes: rotate the keys afterwards.

## GitHub Actions

Nothing to do. CI runs from `.github/workflows/ci.yml` on every push and pull request, with its own `postgres:16` service (not Neon) and no secrets. Checks: Ruff, pytest, PDF build check, ESLint, Prettier, Vitest and the build.

## Meta WhatsApp Cloud API (FYP-2)

**FYP-2, not needed now.** Planned for the daily brief and alerts. Outline: create an app at developers.facebook.com, add the **WhatsApp** product, use the free test number (`WHATSAPP_PHONE_NUMBER_ID`), a temporary access token (`WHATSAPP_TOKEN`, expires after about 24 hours), your own number as a test recipient, and a made-up `WHATSAPP_VERIFY_TOKEN` for the webhook. The webhook needs a public URL: to be decided in FYP-2.

## Free hosting (FYP-2)

**FYP-2, not needed now** (deployment in July 2027; providers to be decided then).

| Part | Options | Outline |
|------|---------|---------|
| Frontend | Vercel or Netlify | Import the repo, build with `npm run build`, set `VITE_API_URL` to the backend URL |
| Backend | Render or Koyeb | Web service from the repo, `pip install -r requirements/base.txt`, start with `uvicorn core.backend.main:app --host 0.0.0.0 --port <port>`, copy all backend env vars |
| Database | Neon | Already in the cloud |

Before going live: `ENV=production`, real `CORS_ORIGINS`, and the token storage review in [ADR 0018](docs/decisions/0018-token-storage.md).

---

**Whenever code needs a new external service or env var, add it here and to `.env.example`.**
