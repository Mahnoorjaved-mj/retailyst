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

Full download guide (links, Kaggle account, licences, exact files): [INTEGRATIONS.md – Datasets](../INTEGRATIONS.md#datasets). `ml/data/` is git-ignored: never commit dataset files.

| Dataset | Used by | Download | Put files in |
|---|---|---|---|
| Instacart Market Basket Analysis | Assortment | https://www.kaggle.com/competitions/instacart-market-basket-analysis/data (on 7 Dec 2026 this page was missing; community copy: https://www.kaggle.com/datasets/psparks/instacart-market-basket-analysis) | `ml/data/instacart/` |
| M5 Forecasting – Accuracy | Stock | https://www.kaggle.com/competitions/m5-forecasting-accuracy/data | `ml/data/m5/` |
| UCI Online Retail II | Assortment (second test) | https://archive.ics.uci.edu/dataset/502/online+retail+ii | `ml/data/online_retail_ii/` |
| dunnhumby – The Complete Journey | Pricing | https://www.dunnhumby.com/source-files/ | `ml/data/dunnhumby/` |
| Retailyst demo data | All apps (fallback) | `python tools/make_demo_data.py` | `ml/data/demo/` |

Check what is on your PC:

```powershell
python ml/eval/check_datasets.py
```

## Assortment evaluation

`ml/eval/assortment_eval.py` uses the first dataset it finds (Instacart, then Online Retail II, then the demo data), or the one given with `--dataset instacart|online_retail_ii|demo`.

- Instacart: needs `order_products__prior.csv`. Run `python ml/eval/assortment_eval.py --dataset instacart --max-bills 200000 --min-support 0.001`. On a PC with little memory, use a smaller `--max-bills`.
- Online Retail II: needs `online_retail_II.xlsx` (both sheets are read) or a CSV export. Run `python ml/eval/assortment_eval.py --dataset online_retail_ii`. Cancelled invoices (starting with C) are left out.

Results go to `assortment_app/docs/results.md` and the `model_runs` table.

## dunnhumby The Complete Journey (Pricing evaluation)

`ml/eval/pricing_eval.py` uses dunnhumby The Complete Journey when it is there, otherwise the demo data (`ml/data/demo/sales.csv`, `products.csv` and `summary.json`). It prints which one it used.

1. Download "The Complete Journey" from https://www.dunnhumby.com/source-files/ (free, short form first).
2. Unzip and put `transaction_data.csv` and `product.csv` in `ml/data/dunnhumby/`.
3. Run from the repo root:

```powershell
python ml/eval/pricing_eval.py --max-products 3000
```

- Shelf price per line = (SALES_VALUE − RETAIL_DISC − COUPON_MATCH_DISC) ÷ QUANTITY; a week is a promo week when most units had a loyalty discount (RETAIL_DISC).
- The data has no cost prices, so the rule check uses cost = 70% of each product's median price.
- `--max-products` keeps the most-sold products (fewer = less memory). `--no-db` skips saving to `model_runs`.

Results go to `pricing_app/docs/results.md` and the `model_runs` table (app `pricing`).

## M5 dataset (Stock evaluation)

`ml/eval/stock_eval.py` uses M5 when `ml/data/m5/calendar.csv` is there, otherwise the demo data (`ml/data/demo/sales.csv` and `products.csv`). It prints which one it used.

1. Sign in at kaggle.com (free), open https://www.kaggle.com/competitions/m5-forecasting-accuracy/data, accept the rules (Late Submission) and download the data (about 450 MB unpacked).
2. Unzip and put `sales_train_evaluation.csv` (or `sales_train_validation.csv`), `calendar.csv` and `sell_prices.csv` in `ml/data/m5/`.
3. Run from the repo root:

```powershell
.venv\Scripts\python ml\eval\stock_eval.py --dataset m5 --m5-store CA_1 --m5-category HOBBIES
```

- Subset: one store and one category (default `CA_1` and `HOBBIES`, about 560 items), the last 365 days. The department (`dept_id`) is used as the category; the weekly sell price is the price.
- `--origins 4 --step 14` (default) holds out the last 8 weeks. `--no-db` skips saving to `model_runs`.
- A bigger category (`FOODS`) needs more memory and time; try it only on a PC with 8 GB free.

Results go to `stock_app/docs/results.md` and the `model_runs` table (app `stock`).
