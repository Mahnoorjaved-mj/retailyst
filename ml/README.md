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
