# Demo Preparation Guide

This guide starts a local demo without resetting databases or deleting historical data. The project uses local PostgreSQL, MongoDB and Qdrant services from `docker-compose.yml`.

## 1. Start infrastructure and configure the API

From the repository root in PowerShell:

```powershell
docker compose up -d postgres mongodb qdrant
if (-not (Test-Path backend/.env)) { Copy-Item backend/.env.example backend/.env }
```

Edit `backend/.env` locally. Keep provider credentials private. Gemini calls require a valid Google API key. LangSmith remains disabled unless deliberately configured.

## 2. Install and migrate

```powershell
py -3.12 -m venv backend/.venv
backend/.venv/Scripts/python.exe -m pip install -r backend/requirements.txt
Set-Location backend
.\.venv\Scripts\python.exe -m alembic upgrade head
Set-Location ..
```

Migrations apply schema changes; do not downgrade or drop tables to prepare a demo.

## 3. Prepare demo records carefully

Before running the preparation script, inspect the target database and tomorrow's existing visits, slots and waiting-list rows. The script takes a PostgreSQL advisory transaction lock and skips the entire preparation when any of those tomorrow records already exist. When it proceeds, it creates or reuses demo customers/technicians and adds visits, slots and waiting-list entries. It preserves existing do-not-call preferences and does not delete historical rows.

```powershell
backend/.venv/Scripts/python.exe scripts/prepare_demo.py
```

This script writes to PostgreSQL. Run it only when you intend to prepare the local demo database. Do not run both `seed_database.py` and the preparation script without reviewing their conditions and target data.

Knowledge ingestion is separate. Review Qdrant target configuration and provider access before running it because it writes vectors and requests embeddings:

```powershell
backend/.venv/Scripts/python.exe scripts/ingest_knowledge.py
```

## 4. Start services

Start the API from `backend`:

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8001
```

In another PowerShell terminal:

```powershell
Set-Location frontend
npm install
if (-not (Test-Path .env.local)) { Copy-Item .env.example .env.local }
npm run dev
```

Open `http://localhost:5173`, API documentation at `http://127.0.0.1:8001/docs`, and inspect readiness at `http://127.0.0.1:8001/ready`.

## 5. Demo path

1. Show the dashboard and tomorrow's API-backed schedule metrics.
2. Open Call Studio and start a text simulation for an actionable queue item. Use a supported DTMF or text response. The UI does not place a real call.
3. Show appointment and technician schedule views after an operation changes data.
4. Open the waiting list, request eligible slots and accept only a slot returned by the backend.
5. Show a human-review item and use a guarded operator action only when the intended demo record is safe to resolve.
6. Show activity/session audit views as read-only evidence.

Do not reset LangGraph checkpoints or delete demo/history data between demonstrations. Do not claim a LangSmith trace unless the actual project run is visible and its link has been retained.

## 6. Final preflight

Use the commands and evidence status in [testing_report.md](testing_report.md). Check that ignored environment files remain unstaged with `git status --short` and `git check-ignore -v backend/.env backend/.venv frontend/node_modules`. Do not include virtual environments, `node_modules`, build output, or local database contents in an archive.
