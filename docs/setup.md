# Setup (Windows)

Purpose: Step-by-step guide to run Retailyst on a Windows computer using PowerShell.

## Prerequisites

| Tool | Version | Check with |
|------|---------|------------|
| Python | 3.12 | `py -3.12 --version` |
| Node.js | 22.22 or newer (24 LTS recommended) | `node --version` |
| Git | any recent | `git --version` |

## 1. Create the Neon databases

You need two Neon connection strings: one for development and one for tests.

1. Sign up at neon.tech and create the project `retailyst`.
2. Copy the main connection string. This is `DATABASE_URL`.
3. Create a second database called `retailyst_test` (or a branch called `test`). Copy its connection string. This is `TEST_DATABASE_URL`.

Tests delete all data in the test database. Never use the main branch for `TEST_DATABASE_URL`.

Click-by-click steps are in [INTEGRATIONS.md](../INTEGRATIONS.md#neon-postgresql).

## 2. Install and run

Run these in PowerShell from the repo root.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements/dev.txt
npm install
Copy-Item .env.example .env
```

Open `.env` and fill the values. Create a JWT secret with:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Then create the tables and the first user:

```powershell
alembic upgrade head
python -m core.scripts.seed_super_admin
```

Start the backend:

```powershell
uvicorn core.backend.main:app --reload
```

- API: http://localhost:8000
- API docs: http://localhost:8000/docs

Open a second terminal, activate the venv again, and start the frontend:

```powershell
npm run dev
```

- App: http://localhost:5173
- Log in with `SUPER_ADMIN_EMAIL` and `SUPER_ADMIN_PASSWORD` from `.env`.

## 3. Run tests and checks

```powershell
pytest
ruff check . ; ruff format --check .
npm run lint ; npm test ; npm run build
```

`pytest` needs `TEST_DATABASE_URL` in `.env`.

## Environment variables

| Variable | Example / note |
|----------|----------------|
| `ENV` | `development` |
| `DATABASE_URL` | Neon main branch. `postgresql://` is changed to `postgresql+psycopg://` automatically. |
| `TEST_DATABASE_URL` | Neon `test` branch. Tests delete all data here. |
| `JWT_SECRET` | Long random string (see command above). |
| `JWT_ACCESS_MINUTES` | `15` |
| `JWT_REFRESH_DAYS` | `7` |
| `CORS_ORIGINS` | Comma separated. Default `http://localhost:5173`. |
| `SUPER_ADMIN_EMAIL` | Email of the first super admin. |
| `SUPER_ADMIN_PASSWORD` | Password of the first super admin (8+ characters). |
| `VITE_API_URL` | `http://localhost:8000` |

Never commit `.env`. Only `.env.example` is committed.

## Troubleshooting

### "Running scripts is disabled on this system"

PowerShell blocks the venv activate script. Run once:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

Then run `.\.venv\Scripts\Activate.ps1` again.

### First request is slow or times out (Neon cold start)

- Neon free compute sleeps after 5 minutes idle.
- The first request after sleep can take a few seconds.
- Wait and try again. `/api/v1/health` may return 503 once, then work.

### Port already in use

Find the process on the port (8000 or 5173):

```powershell
Get-NetTCPConnection -LocalPort 8000 | Select-Object OwningProcess
Stop-Process -Id <OwningProcess>
```

Or run the backend on another port:

```powershell
uvicorn core.backend.main:app --reload --port 8001
```

If you change the backend port, also change `VITE_API_URL` in `.env`.
