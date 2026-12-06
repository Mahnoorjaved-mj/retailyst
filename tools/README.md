# Tools

Purpose: helper scripts for development and testing that are not part of the app.

| Tool | Status | What it does |
|---|---|---|
| `pos_simulator.py` | To be built in Phase 3 | Sends fake POS sales to the webhook so we can test without a real shop |
| `make_demo_data.py` | Phase 2 | Creates a small demo store (3 branches, ~300 products, ~90 days of sales) as CSV files in `ml/data/demo/` |

## How to run

Run tools from the repo root with the venv active:

```powershell
.\.venv\Scripts\Activate.ps1
python tools/make_demo_data.py
```
