# Assortment – evaluation results

Purpose: how well "bought together" recommendations work, compared with a simple baseline.

Date: 2026-12-06. Saved in `model_runs`: no (no database).

## Setup

| Item | Value |
|------|-------|
| Dataset | Retailyst demo data (tools/make_demo_data.py, seed 42) |
| Bills used | 34,605 (train 27,684, test 6,921) |
| Test cases (test bills with 2+ products, one product hidden) | 6,064 |
| Mining | FP-Growth, min support 0.50%, item sets up to 3 products |
| Rules kept for recommending | min confidence 5%, min lift 1.0 |
| Rules found | 134 |
| Random seed | 42 |

## Results (top 5 recommendations)

| Method | HitRate@5 | Precision@5 | Recall@5 |
|--------|-----------|-------------|----------|
| FP-Growth rules | 0.256 | 0.051 | 0.256 |
| FP-Growth + popular | 0.279 | 0.056 | 0.279 |
| Most popular (baseline) | 0.187 | 0.037 | 0.187 |

- One product is hidden per test bill, so Recall@5 equals HitRate@5, and Precision@5 = HitRate@5 / 5.
- **FP-Growth rules** recommend only products that a rule links to the bill, so some bills get fewer than 5.
- **FP-Growth + popular** fills the empty places with the most popular products.

## Speed: FP-Growth vs Apriori (same training bills, same min support)

| Algorithm | Seconds | Item sets |
|-----------|---------|-----------|
| FP-Growth | 0.31 | 262 |
| Apriori | 1.24 | 262 |

Both ran on all training bills.

## Rerun

```powershell
python tools/make_demo_data.py          # only if you use the demo data
python ml/eval/assortment_eval.py
```

To use Instacart or Online Retail II instead, see `ml/README.md`.
