# ML workspace

Purpose: experiments, notebooks and model evaluation that sit outside the running app.

| Folder | What goes here |
|---|---|
| `data/` | Datasets (git-ignored, see `data/README.md`) |
| `notebooks/` | Jupyter notebooks for exploration. Name them `<app>-<topic>.ipynb`, e.g. `stock-ets-baseline.ipynb` |
| `eval/` | Scripts and result tables for model evaluation (HitRate@5, WAPE, R², assistant accuracy) |

Rules:
- Code that the app runs in production goes in `apps/<app>/backend/`, not here.
- Clear notebook outputs before committing large results.
