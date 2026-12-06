# Retailyst

Retailyst – a data analyst for medium-size retail stores, in the form of software (Final Year Project).

One parent platform (`core/`) and four apps on the same data: **Assortment**, **Stock**, **Pricing** and **AI Assistant**.

## Quick start (Windows PowerShell)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
npm install
Copy-Item .env.example .env   # fill in values, see INTEGRATIONS.md
alembic upgrade head
python -m core.scripts.seed_super_admin
uvicorn main:app --reload     # backend: http://localhost:8000
npm run dev                   # frontend (second terminal): http://localhost:5173
```

Full guide: [docs/setup.md](docs/setup.md).

## Documentation

- [docs/README.md](docs/README.md) – index of all docs
- [PROGRESS.md](PROGRESS.md) – what is done and what is next
- [INTEGRATIONS.md](INTEGRATIONS.md) – services to set up by hand
- [CHANGELOG.md](CHANGELOG.md) – notes per phase
