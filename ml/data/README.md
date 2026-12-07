# ML data

Purpose: local place for datasets used to train and test models.

- Files in this folder are **not** committed (they are large). Only this README and `.gitkeep` are in Git.
- Put each dataset in its own folder (names in the table). The evaluation scripts look there.
- Write the source, licence and download date of each dataset in the table below.

| Dataset | Source | Licence | Used by | Downloaded on |
|---|---|---|---|---|
| Instacart Market Basket Analysis → `instacart/` | Kaggle (community copy if the competition page is missing) | Instacart: non-commercial research | Assortment | Not yet |
| M5 Forecasting – Accuracy → `m5/` | Kaggle competition | Kaggle competition rules | Stock | Not yet |
| UCI Online Retail II → `online_retail_ii/` | UCI Machine Learning Repository | CC BY 4.0 | Assortment (second test) | Not yet |
| dunnhumby The Complete Journey → `dunnhumby/` | dunnhumby source files | dunnhumby terms (form) | Pricing | Not yet |
| Retailyst demo data → `demo/` | `python tools/make_demo_data.py` | Our own | All apps | Made by the script |

Download steps: [INTEGRATIONS.md – Datasets](../../INTEGRATIONS.md#datasets). Check: `python ml/eval/check_datasets.py`.
