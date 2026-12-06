# ML workspace

Purpose: experiments, notebooks and model evaluation that sit outside the running app.

| Folder | What goes here |
|---|---|
| `data/` | Datasets (git-ignored, see `data/README.md`) |
| `notebooks/` | Jupyter notebooks for exploration. Name them `<app>-<topic>.ipynb`, e.g. `stock-ets-baseline.ipynb` |
| `eval/` | Scripts and result tables for model evaluation (HitRate@5, WAPE, R², assistant accuracy) |

Rules:
- Code that the app runs in production goes in `<app>_app/backend/` (for example `stock_app/backend/`), not here.
- Clear notebook outputs before committing large results.

## Getting the datasets

- `ml/data/` is git-ignored. Every team member creates or downloads the data on their own PC.
- Demo data (Phase 2): run `python tools/make_demo_data.py` from the repo root. It writes CSV files to `ml/data/demo/`.
- Public datasets for model training: to be decided in Phase 3. Each one will be listed in [data/README.md](data/README.md) with its source and licence.

## Public datasets for the Assortment evaluation

`ml/eval/assortment_eval.py` uses the first dataset it finds: Instacart, then Online Retail II, then the demo data.

### Instacart Market Basket Analysis (about 700 MB unpacked)

1. Sign in at kaggle.com (free) and open the dataset "Instacart Market Basket Analysis".
2. Download and unzip. Put the CSV files in `ml/data/instacart/` (at least `order_products__prior.csv` and `products.csv`).
3. Run `python ml/eval/assortment_eval.py --max-bills 200000 --min-support 0.001`. On a PC with little memory, use a smaller `--max-bills`.

### UCI Online Retail II

1. Download "Online Retail II" from the UCI Machine Learning Repository (free).
2. Put `online_retail_II.xlsx` (or a CSV export) in `ml/data/online_retail/`.
3. Run `python ml/eval/assortment_eval.py`. Cancelled invoices (starting with C) are left out.

Results go to `assortment_app/docs/results.md` and the `model_runs` table.
