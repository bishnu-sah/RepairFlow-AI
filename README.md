# RepairFlow AI

RepairFlow AI is a repair-service operations demo built around a stateful, multi-agent conversation workflow. It accepts text-simulated customer responses, extracts repair details, answers supported questions from a vector-backed knowledge base, and coordinates scheduling or human review. The current Call Studio does not place telephone calls.

## Project status

- Backend: FastAPI, LangGraph and service/repository layers; PostgreSQL-backed business data and LangGraph checkpoints; MongoDB audit events; Qdrant retrieval.
- Frontend: React, TypeScript and Vite. Phases 4.1 and 4.2 are implemented; frontend feature work is frozen for submission preparation.
- Tests: the read-only API smoke suite was rerun during submission preparation: 34 passed.
- Assignment source: the original Shramii assignment PDF was not present in the workspace, so the compliance map records what can be verified without claiming an exact PDF review.

## Architecture

The FastAPI application exposes versioned resources under `/api/v1`. The LangGraph workflow routes calls through calling, detail extraction, RAG, decision and human-review nodes. PostgreSQL stores operational records and persistent graph checkpoints; MongoDB stores auditable conversation and agent events; Qdrant stores embeddings for retrieval. The React app consumes these APIs and does not run AI generation during background polling.

See [the architecture overview](docs/architecture.md), [agent workflow](docs/agent_workflow.md), and [database design](docs/database_design.md). The [assignment compliance map](docs/assignment_compliance.md) distinguishes inspected evidence from requirements that cannot be verified without the original PDF.

## Technology stack

| Area | Technology |
|---|---|
| API | Python, FastAPI, Pydantic, SQLAlchemy, Alembic |
| Workflow | LangGraph, LangChain |
| Language model and embeddings | Google Gemini through LangChain integrations; configured by environment |
| Relational data and graph persistence | PostgreSQL, psycopg, LangGraph Postgres checkpointer |
| Audit and transcripts | MongoDB, PyMongo |
| Retrieval | Qdrant, LangChain Qdrant vector store |
| Frontend | React 18, TypeScript, Vite, React Router, lucide-react |
| Optional observability | LangSmith, disabled by default |

## Installation and local run

Prerequisites: Python 3.12, Node.js/npm, and Docker Desktop or compatible Docker Engine. From the repository root in PowerShell:

```powershell
docker compose up -d postgres mongodb qdrant
py -3.12 -m venv backend/.venv
backend/.venv/Scripts/python.exe -m pip install -r backend/requirements.txt
if (-not (Test-Path backend/.env)) { Copy-Item backend/.env.example backend/.env }
```

Edit `backend/.env` with local configuration. The Compose file publishes PostgreSQL on `127.0.0.1:5433`, MongoDB on `127.0.0.1:27017`, and Qdrant on `127.0.0.1:6333`. The Compose PostgreSQL credential is a development-only default; do not reuse it outside a local demo.

Apply the existing schema and start the API:

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8001
```

In another terminal, from the repository root:

```powershell
Set-Location frontend
npm install
if (-not (Test-Path .env.local)) { Copy-Item .env.example .env.local }
npm run dev
```

Open `http://localhost:5173`. The API docs are at `http://127.0.0.1:8001/docs`; the OpenAPI document is at `/openapi.json`.

## Environment variables

Backend settings are loaded from `backend/.env`. `backend/.env.example` contains local placeholders, not credentials.

| Variable | Required | Purpose |
|---|---:|---|
| `DATABASE_URL` | Yes | SQLAlchemy PostgreSQL connection URL; local Compose uses port 5433. |
| `MONGODB_URL` | Yes | MongoDB connection URL. |
| `MONGODB_DATABASE` | Yes | MongoDB database name. |
| `QDRANT_URL` | Yes | Qdrant HTTP URL. |
| `QDRANT_COLLECTION` | Yes | Vector collection name. |
| `APP_NAME`, `APP_ENV`, `DEBUG` | No | Application metadata and FastAPI debug setting. |
| `EMBEDDING_MODEL`, `EMBEDDING_DIMENSIONS` | No | Embedding model and expected vector size (defaults: `gemini-embedding-001`, 768). |
| `RAG_TOP_K`, `RAG_SCORE_THRESHOLD` | No | Retrieval count and similarity threshold. |
| `GOOGLE_API_KEY`, `LLM_MODEL` | Provider-dependent | Gemini credential and model. Keep the key out of source control. |
| `LANGSMITH_TRACING`, `LANGSMITH_API_KEY`, `LANGSMITH_PROJECT`, `LANGSMITH_ENDPOINT` | No | Optional LangSmith tracing. Tracing defaults off. |
| `CALL_MODE` | No | Call configuration; default is `simulation`. No live telephony adapter is present. |
| `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_PHONE_NUMBER` | No | Settings placeholders; live Twilio integration is not implemented. |

Frontend uses `VITE_API_BASE_URL` from `frontend/.env.example`; its default is `http://127.0.0.1:8001`. Do not put private API credentials in Vite variables because they are bundled into the client.

## Agent responsibilities

- **Calling Agent**: issues the simulated confirmation prompt and classifies DTMF/no-answer events.
- **Detail Agent**: extracts appliance, problem, location and urgency details; requests clarification when required; detects supported safety and opt-out phrases.
- **RAG Agent**: retrieves service knowledge from Qdrant and returns supported answers; missing knowledge can route to human review.
- **Decision Agent**: applies appointment, cancellation, reschedule, slot and waiting-list rules through backend services.
- **Human Review Agent**: records escalation/task state and pauses the workflow for operator action.
- **Human resolution nodes**: resume the persisted graph after a guarded operator action.

The diagram and transition details are in [docs/agent_workflow.md](docs/agent_workflow.md).

## API endpoints

All business endpoints are under `/api/v1`.

| Resource | Endpoints |
|---|---|
| System | `GET /status`; root `GET /`, `/health`, and `/ready` are outside the versioned prefix. |
| Dashboard | `GET /dashboard`, `GET /dashboard/tomorrow` |
| Customers | `GET /customers`, `GET /customers/{customer_id}` |
| Visits | `GET /visits`, `GET /visits/tomorrow`, `GET /visits/{visit_id}` |
| Technicians | `GET /technicians`, `GET /technicians/{technician_id}`, `GET /technicians/available-slots` |
| Calls | `GET /calls/queue`, `POST /calls/start`, `GET /calls/{session_id}`, `POST /calls/{session_id}/respond` |
| Schedule | `GET /schedule`, `GET /schedule/tomorrow`, `GET /schedule/technician/{technician_id}` |
| Waiting list | `GET /waiting-list`, `GET /waiting-list/candidates/{slot_id}`, `GET /waiting-list/{waiting_id}`, `POST /waiting-list/{waiting_id}/accept`, `POST /waiting-list/{waiting_id}/decline` |
| Human review | `GET /escalations`, `GET /escalations/pending`, `GET /escalations/{task_id}`, `POST /escalations/{task_id}/assign`, `POST /escalations/{task_id}/resolve` |
| Audit | `GET /logs/transcripts`, `/extracted-details`, `/decisions`, `/executions`, `/escalations`, and `/session/{session_id}` |

Request and response schemas and exact query parameters are authoritative in `/openapi.json`.

## Demo preparation

To prepare tomorrow's demo data, first review the current database and the script behavior. The existing `scripts/prepare_demo.py` takes a PostgreSQL advisory transaction lock and skips seeding if tomorrow already has visits, slots or waiting-list entries; otherwise it adds demo records. Run it only against the intended local demo database:

```powershell
backend/.venv/Scripts/python.exe scripts/prepare_demo.py
```

The knowledge ingestion command writes/upserts embeddings to Qdrant and calls the configured embedding provider. Review the target collection and credentials before running it:

```powershell
backend/.venv/Scripts/python.exe scripts/ingest_knowledge.py
```

The `data/conversation_samples.jsonl` file contains exactly ten labelled synthetic examples for assignment review. These are examples, not production transcripts and not a training pipeline.

## Testing and observability

Run API smoke checks from `backend` while the intended API is available:

```powershell
.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider tests\test_api_smoke.py -q
```

Build the frontend from `frontend`:

```powershell
npm.cmd run build
```

The verified run and evidence limits are recorded in [docs/testing_report.md](docs/testing_report.md). LangSmith configuration and opt-in trace test code exist, but no trace URL or saved successful/failed trace result was available for this submission pass. Tracing tests require a valid external LangSmith configuration and should not be described as executed unless run explicitly.

## Security and repository hygiene

The root `.gitignore` excludes `.env` files, virtual environments, Python caches, `node_modules`, Vite output, local database files and common key/credential files. The repository contains a local `backend/.env` and `backend/.venv`; they are ignored and must not be staged. `backend/.env.example` is a placeholder template and contains no real keys. Review `git status --short` and `git check-ignore` before preparing a submission archive. No GitHub push was performed.

## Submission documentation

- [Architecture](docs/architecture.md)
- [Agent workflow](docs/agent_workflow.md)
- [Database design](docs/database_design.md)
- [Testing report](docs/testing_report.md)
- [Demo guide](docs/demo_guide.md)
- [Assignment compliance and gaps](docs/assignment_compliance.md)
