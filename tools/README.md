# Tools

Purpose: helper scripts for development and testing that are not part of the app.

| Tool | Status | What it does |
|---|---|---|
| `pos_simulator.py` | Phase 3 | Sends signed fake POS sales to the webhook so we can test without a real shop |
| `make_demo_data.py` | Phase 2 | Creates a demo store (3 branches, ~300 products, 6 months of sales) as CSV files in `ml/data/demo/` |
| `setup_demo.py` | Phase 3 | Resets the demo store "Al-Noor Mart", uploads the demo files, runs every app and prints the logins |
| `screenshots.py` | Phase 6 | Saves the main screens to `docs/screenshots/` with Playwright and the installed Chrome (both servers must be running) |
| `check_llm.py` | Phase 6 | Sends one short message to Gemini and Groq and checks tool calling (needs the keys in `.env`) |
| `build_docs_pdf.py` | Phase 3 | Builds the PDFs in `docs/pdf/` from the Markdown docs (`--check` tells if they are out of date) |

## How to run

Run tools from the repo root with the venv active:

```powershell
.\.venv\Scripts\Activate.ps1
python tools/make_demo_data.py
```

`make_demo_data.py` options: `--out` (default `ml/data/demo`), `--days` (default 182),
`--end-date YYYY-MM-DD` (default yesterday) and `--seed` (default 42). It writes
`products.csv` (latest cost), `sales.csv` (UTF-8 with BOM), `stock.csv`, `cost_changes.csv`
(earlier costs with their `Valid From` date) and `summary.json`. The sales file includes a few
bad rows, duplicate lines and refunds on purpose, to test the upload checks. It also has a
weekly pattern (Friday to Sunday busier), a payday pattern (days 1-5 busier), a small trend,
4-6 short promotions, about 40 products with 3-5 price changes and a known price elasticity,
cost rises without a price change (margin squeeze), low stock on a few fast movers and about
18 dead-stock products (no sales in the last 60+ days). `summary.json` lists all of these.
Promotions, price and cost changes need `--days` 56 or more; dead stock needs 100 or more.
`ml/data/` is git-ignored, so the generated files stay local.

## Try the demo data

1. Run `python tools/make_demo_data.py`.
2. Log in as a Store Admin. Add branches with codes `BR01`, `BR02` and `BR03` (Settings > Branches).
3. In **Data > Upload data**, upload in this order: `products.csv` (kind Products), `sales.csv` (Sales), `stock.csv` (Stock).
4. Expected report for `sales.csv` (seed 42): about 167,000 rows (under the 200,000-row upload limit), 12 rejected (10 bad rows + 2 duplicate lines), the rest loaded. Uploading it again loads nothing: every bill is "already loaded".
5. **Data > Product matching** shows the 10 name variants (for example "Coca Cola 1.5L" and "Coca-Cola 1.5L").

## POS simulator

1. Start the backend. `WEBHOOK_SIGNING_SECRET` must be set in `.env`.
2. As Store Admin: **Settings > POS webhook > Create key**. Copy the Key ID and the Secret.
3. Run:
   ```powershell
   python tools/pos_simulator.py --store-key-id <key id> --secret <secret> --count 20 --rate 60 --duplicate 3 --bad 2
   ```
4. It prints one line per bill. Expected: `202` for new bills, `200 {"duplicate": true}` for the 3 resent bills. The 2 bad bills are queued and then shown under **Problems** with their reasons.

| Option | Meaning | Default |
|--------|---------|---------|
| `--store-key-id`, `--secret` | The store's key | required |
| `--url` | Ingest address | `http://localhost:8000/api/v1/ingest/sales` |
| `--rate` | Bills per minute (0 = no wait) | 60 |
| `--count` | Number of bills | 20 |
| `--branch` | Branch code | `BR01` |
| `--bad` | Number of invalid bills (zero quantity, negative price, unknown branch, future date) | 0 |
| `--duplicate` | Bills sent a second time | 0 |
| `--products` | Products CSV for realistic SKUs and prices | `ml/data/demo/products.csv` |
