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

## dunnhumby The Complete Journey (Pricing evaluation)

`ml/eval/pricing_eval.py` uses dunnhumby The Complete Journey when it is there, otherwise the demo data (`ml/data/demo/sales.csv`, `products.csv` and `summary.json`). It prints which one it used.

1. Download "The Complete Journey" from the dunnhumby source files page (free, sign-up needed; also on Kaggle as "dunnhumby - The Complete Journey").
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

1. Sign in at kaggle.com (free) and open the competition "M5 Forecasting - Accuracy" (Walmart daily sales). Accept the rules and download the data (about 450 MB unpacked).
2. Unzip and put `sales_train_evaluation.csv` (or `sales_train_validation.csv`), `calendar.csv` and `sell_prices.csv` in `ml/data/m5/`.
3. Run from the repo root:

```powershell
.venv\Scripts\python ml\eval\stock_eval.py --dataset m5 --m5-store CA_1 --m5-category HOBBIES
```

- Subset: one store and one category (default `CA_1` and `HOBBIES`, about 560 items), the last 365 days. The department (`dept_id`) is used as the category; the weekly sell price is the price.
- `--origins 4 --step 14` (default) holds out the last 8 weeks. `--no-db` skips saving to `model_runs`.
- A bigger category (`FOODS`) needs more memory and time; try it only on a PC with 8 GB free.

Results go to `stock_app/docs/results.md` and the `model_runs` table (app `stock`).
