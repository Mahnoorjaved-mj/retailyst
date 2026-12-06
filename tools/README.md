# Tools

Purpose: helper scripts for development and testing that are not part of the app.

| Tool | Status | What it does |
|---|---|---|
| `pos_simulator.py` | Phase 3 | Sends signed fake POS sales to the webhook so we can test without a real shop |
| `make_demo_data.py` | Phase 2 | Creates a small demo store (3 branches, ~300 products, ~90 days of sales) as CSV files in `ml/data/demo/` |

## How to run

Run tools from the repo root with the venv active:

```powershell
.\.venv\Scripts\Activate.ps1
python tools/make_demo_data.py
```

`make_demo_data.py` options: `--out` (default `ml/data/demo`), `--days` (default 90),
`--end-date YYYY-MM-DD` (default yesterday) and `--seed` (default 42). It writes
`products.csv`, `sales.csv` (UTF-8 with BOM), `stock.csv` and `summary.json`. The sales file
includes a few bad rows, duplicate lines and refunds on purpose, to test the upload checks.
`ml/data/` is git-ignored, so the generated files stay local.

## Try the demo data

1. Run `python tools/make_demo_data.py`.
2. Log in as a Store Admin. Add branches with codes `BR01`, `BR02` and `BR03` (Settings > Branches).
3. In **Data > Upload data**, upload in this order: `products.csv` (kind Products), `sales.csv` (Sales), `stock.csv` (Stock).
4. Expected report for `sales.csv` (seed 42): about 118,000 rows, 12 rejected (10 bad rows + 2 duplicate lines), the rest loaded. Uploading it again loads nothing: every bill is "already loaded".
5. **Data > Product matching** shows the 10 name variants (for example "Coca Cola 1.5L" and "Coca-Cola 1.5L").

## POS simulator

1. Set `WEBHOOK_SIGNING_SECRET` in `.env` and start the backend.
2. As Store Admin: **Settings > POS webhook > Create key**. Copy the Key ID and the Secret.
3. Run:
   ```powershell
   python tools/pos_simulator.py --key-id <key id> --secret <secret> --bills 20 --resend 3 --bad-signature
   ```
4. Expected: every bill accepted; the 3 resent bills come back as `duplicates`; the bad signature gets `401`.

Options: `--branch BR02`, `--batch 50` (bills per request, max 500), `--products ml/data/demo/products.csv` (default; uses demo SKUs and prices), `--url` (default `http://localhost:8000/api/v1/webhooks/pos/sales`), `--seed`.
