# RepairFlow AI

> Intelligent multi-agent AI system for appliance repair operations, appointment confirmation and technician scheduling.

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-Agent%20orchestration-6741D9)](https://www.langchain.com/langgraph)
[![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![API smoke tests](https://img.shields.io/badge/API%20smoke%20tests-34%20passed-success)](docs/testing_report.md)
[![Mode](https://img.shields.io/badge/Call%20mode-Text%20simulation-blue)](#features)

RepairFlow AI was developed for the Shramii AI/ML Intern Assignment: Voice AI Agent. It demonstrates how stateful AI agents can help a repair-service business confirm bookings, collect customer details, recover unused technician capacity and escalate complex cases.

The original mock scenario comprises **10 booked visits, 3 technicians and 4 waiting-list customers**. Additional test fixtures may coexist with the original dataset. All interactions use mock data. Call Studio is a text-based call simulator; it does not place real telephone calls.

## Features

- DTMF-based confirmation, cancellation and rescheduling, including wrong-key and unanswered-call handling.
- English and Hindi/Hinglish text understanding and structured repair-detail extraction.
- Persistent conversation state using LangGraph and PostgreSQL checkpoints.
- Retrieval-augmented generation (RAG) over a short FAQ and price list, with fallback when verified information is unavailable.
- Technician availability checks, transactional scheduling and waiting-list reassignment.
- Urgent safety, unclear-intent and unknown-answer escalation to human operators.
- Persistent customer opt-out preferences and call queue exclusion.
- React dashboard with state-aware Call Studio, read-only completed sessions, appointment and schedule views, human review, activity logs and automatic data refresh.
- LangSmith execution tracing with publicly shared successful and failed runs.

## System architecture

```mermaid
flowchart TD
    UI["React + TypeScript dashboard"] <-->|REST API / JSON| API["FastAPI"]
    API <--> LG["LangGraph stateful workflow"]
    LG --> CALL["Calling Agent"]
    CALL -->|Confirm or reschedule| DETAIL["Detail Agent"]
    CALL -->|Cancel| DECISION["Decision Agent"]
    CALL -->|Unresolved input| HUMAN["Human Review"]
    DETAIL -->|FAQ| RAG["RAG Agent"]
    RAG -->|Supported answer| DETAIL
    RAG -->|Unknown answer| HUMAN
    DETAIL -->|Complete details or opt-out| DECISION
    DETAIL -->|Urgent or unclear| HUMAN
    DECISION -->|Needs review| HUMAN
    HUMAN -->|Guarded operator action| LG
    DETAIL -.-> LLM["LangChain + Google Gemini"]
    RAG -.-> LLM
    RAG <--> QD[("Qdrant vector knowledge base")]
    DECISION --> SVC["Services and repositories"]
    SVC <--> PG[("PostgreSQL operational data")]
    LG <--> CP[("PostgreSQL checkpoints")]
    LG --> AUDIT[("MongoDB audit events")]
    LG -.-> LS["LangSmith tracing"]
```

This is a simplified logical architecture; actual routing depends on workflow state, customer intent and available information.

### Integration design

The proposed integration with an existing booking platform uses versioned REST APIs for customer/booking inputs and schedule updates, with event webhooks for booking changes and call outcomes. In production, webhook authentication, durable delivery/retry, deduplication, failure reporting and reconciliation would be required. The external booking platform and webhook transport are design-only, not implemented integrations.

See [architecture overview](docs/architecture.md), [agent workflow](docs/agent_workflow.md), [database design](docs/database_design.md) and the [assignment compliance map](docs/assignment_compliance.md). The original assignment requirements were supplied in text after the initial documentation audit; the linked compliance map should be reviewed against those requirements if it still references the unavailable PDF.

## Technology stack

| Area | Technology |
|---|---|
| API | Python 3.12, FastAPI, Pydantic, SQLAlchemy, Alembic |
| Agent orchestration | LangGraph, LangChain |
| LLM and structured output | Google Gemini through LangChain integrations; Pydantic validation |
| Relational data and checkpoints | PostgreSQL, psycopg, LangGraph Postgres checkpointer |
| Transcripts and audit events | MongoDB, PyMongo |
| Vector retrieval | Qdrant, LangChain Qdrant vector store |
| Frontend | React 18, TypeScript, Vite, React Router, lucide-react |
| Observability | LangSmith (opt-in by configuration) |
| Local infrastructure | Docker Compose |

## Installation and local setup

Prerequisites: Python 3.12, Node.js/npm and Docker Desktop (or a compatible Docker Engine). Run the following from the repository root in PowerShell.

```powershell
docker compose up -d postgres mongodb qdrant
py -3.12 -m venv backend/.venv
backend/.venv/Scripts/python.exe -m pip install -r backend/requirements.txt
if (-not (Test-Path backend/.env)) { Copy-Item backend/.env.example backend/.env }
```

Run Compose from the directory containing the project's Compose file if it is not at the repository root. Edit `backend/.env` with the required local values and valid Gemini credentials for model and embedding calls. Use the documented development credentials for local testing only.

### Backend

In a terminal from the repository root:

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

Verify connectivity in a separate terminal:

```powershell
Invoke-RestMethod http://127.0.0.1:8001/ready
```

### Frontend

In another terminal from the repository root:

```powershell
Set-Location frontend
npm ci
if (-not (Test-Path .env.local)) { Copy-Item .env.example .env.local }
npm run dev
```

| Service | Local address |
|---|---|
| React dashboard | http://localhost:5173 |
| FastAPI | http://127.0.0.1:8001 |
| Swagger documentation | http://127.0.0.1:8001/docs |
| Readiness endpoint | http://127.0.0.1:8001/ready |
| PostgreSQL | 127.0.0.1:5433 |
| MongoDB | 127.0.0.1:27017 |
| Qdrant | http://127.0.0.1:6333 |

### Prepare demo data and knowledge base

From the repository root, after database migrations:

```powershell
backend/.venv/Scripts/python.exe scripts/prepare_demo.py
backend/.venv/Scripts/python.exe scripts/ingest_knowledge.py
```

The preparation script uses an advisory transaction lock and skips seeding when tomorrow already has demo records. It preserves existing history. Do not reset an existing database or checkpoint store just to demonstrate fresh calls. Knowledge ingestion writes/upserts vectors to the configured Qdrant collection and uses the embedding provider. Review the target database, collection and credentials before running either script.

## Environment variables

Backend settings are loaded from `backend/.env`. See [backend/.env.example](backend/.env.example) for the configuration template. Do not commit actual credentials.

| Variable | Required | Purpose |
|---|---|---|
| `DATABASE_URL` | Yes | PostgreSQL SQLAlchemy connection URL |
| `MONGODB_URL` | Yes | MongoDB connection URL |
| `MONGODB_DATABASE` | Yes | MongoDB database |
| `QDRANT_URL`, `QDRANT_COLLECTION` | Yes | Vector store connection and collection |
| `APP_NAME`, `APP_ENV`, `DEBUG` | No | Application metadata and debug configuration |
| `GOOGLE_API_KEY`, `LLM_MODEL` | For Gemini calls | Model credentials and model selection |
| `EMBEDDING_MODEL`, `EMBEDDING_DIMENSIONS` | No | Default: gemini-embedding-001, 768 dimensions |
| `RAG_TOP_K`, `RAG_SCORE_THRESHOLD` | No | Retrieval configuration |
| `LANGSMITH_TRACING`, `LANGSMITH_API_KEY`, `LANGSMITH_PROJECT`, `LANGSMITH_ENDPOINT` | Optional for local run | Enable LangSmith tracing and configure the project/endpoint |
| `CALL_MODE` | No | Default: simulation |
| `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_PHONE_NUMBER` | No | Configuration placeholders only; live telephony is not implemented |

Frontend configuration uses `VITE_API_BASE_URL` from [frontend/.env.example](frontend/.env.example). The default is `http://127.0.0.1:8001`. Never include private credentials in Vite variables.

## Agent responsibilities

| Agent | Responsibility |
|---|---|
| Calling Agent | Presents confirmation options, classifies DTMF and unanswered events, records attempts |
| Detail Agent | Extracts appliance, problem, landmark, preferred date/time and urgency; asks for missing details |
| RAG Agent | Retrieves supported answers from the knowledge base or escalates unknown queries |
| Decision Agent | Confirms, cancels and reschedules appointments, matches eligible waiting customers and records decision reasons |
| Human Review Agent | Creates escalation tasks and pauses the workflow for operator action |
| Human resolution nodes | Resume persisted workflows following guarded operator actions |

### Database responsibilities

| Database | Stored data | Rationale |
|---|---|---|
| PostgreSQL | Customers, visits, technicians, technician slots, waiting list, call responses, final schedule, review tasks, graph checkpoints | Relational integrity, transactions, locking, structured filtering and consistent appointment assignments |
| MongoDB | Call transcripts, extracted JSON, agent execution/decision logs and escalation audit events | Flexible event documents, variable conversation payloads and audit history |
| Qdrant | Embeddings and source metadata for FAQ and pricing documents | Semantic similarity retrieval for customer questions |

Slot assignment uses transaction-level locking and business validation to prevent duplicate allocation. Repeated waiting-list acceptance was rejected with HTTP 409; the affected slot retained exactly one assignment.

Example PostgreSQL demonstration: list tomorrow's confirmed/scheduled appointments by technician (Asia/Kolkata date).

```sql
SELECT t.name AS technician, c.name AS customer,
       v.appliance_type, ts.start_time, ts.end_time, v.status
FROM final_schedule fs
JOIN visits v ON fs.visit_id = v.id
JOIN customers c ON v.customer_id = c.id
JOIN technician_slots ts ON fs.slot_id = ts.id
JOIN technicians t ON ts.technician_id = t.id
WHERE ts.slot_date = (CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Kolkata')::date + 1
  AND v.status IN ('scheduled', 'confirmed')
ORDER BY t.name, ts.start_time;
```

See [database design](docs/database_design.md) for schema details, MongoDB document examples and queries. The application also exposes persisted audit evidence through the logs API.

## API endpoints

All business endpoints use the `/api/v1` prefix unless otherwise noted.

| Resource | Routes |
|---|---|
| System | `GET /status`; root `GET /`, `GET /health`, `GET /ready` outside the prefix |
| Dashboard | `GET /dashboard`, `GET /dashboard/tomorrow` |
| Customers | `GET /customers`, `GET /customers/{customer_id}` |
| Visits | `GET /visits`, `GET /visits/tomorrow`, `GET /visits/{visit_id}` |
| Technicians | `GET /technicians`, `GET /technicians/{technician_id}`, `GET /technicians/available-slots` |
| Calls | `GET /calls/queue`, `POST /calls/start`, `GET /calls/{session_id}`, `POST /calls/{session_id}/respond` |
| Schedule | `GET /schedule`, `GET /schedule/tomorrow`, `GET /schedule/technician/{technician_id}` |
| Waiting list | `GET /waiting-list`, `GET /waiting-list/candidates/{slot_id}`, `GET /waiting-list/{waiting_id}`, `POST /waiting-list/{waiting_id}/accept`, `POST /waiting-list/{waiting_id}/decline` |
| Human review | `GET /escalations`, `GET /escalations/pending`, `GET /escalations/{task_id}`, `POST /escalations/{task_id}/assign`, `POST /escalations/{task_id}/resolve` |
| Audit | `GET /logs/transcripts`, `GET /logs/extracted-details`, `GET /logs/decisions`, `GET /logs/executions`, `GET /logs/escalations`, `GET /logs/session/{session_id}` |

The running application's OpenAPI specification at `/openapi.json` is authoritative for request and response schemas.

## Testing and validation

The submission-preparation API smoke run reported **34 passed**. Earlier isolated regression runs reported **12 scheduling tests passed** and **16 decision-agent tests passed**, including deliberate error/rollback cases. The frontend TypeScript and Vite production build also passed.

| Assignment case | Observed behavior |
|---|---|
| 1. Presses 7 | Invalid input handled; repeated invalid inputs produced human review task #29 |
| 2. Does not answer | Three no-answer attempts persisted; call completed |
| 3. Confirms, then says not home | Appointment cancelled; technician slot released |
| 4. Ambiguous time preference | Follow-up clarification requested. A scheduling mismatch found in the original run was corrected and regression-tested; the historical record was preserved |
| 5. Requests a full slot | No suitable slot; human escalation; existing reservations remained unchanged |
| 6. Burning smell | Urgent safety escalation; task #32 persisted |
| 7. Unknown repair price | Unsupported exact compressor price not invented; task #33 persisted |
| 8. Do not call again | Customer preference persisted and queue exclusion verified |

Waiting-list reassignment was demonstrated separately: Riya Sen accepted released slot #18, creating visit #57. A repeated acceptance returned HTTP 409, and an SQL count confirmed one assignment.

The smoke suite can be run from `backend` with the intended API running:

```powershell
.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider tests\test_api_smoke.py -q
```

Frontend build from `frontend`:

```powershell
npm.cmd run build
```

The latest frontend browser interaction tests were not fully rerun after the final UI changes. Detailed evidence and limits: [testing report](docs/testing_report.md).

## LangSmith observability

LangSmith traces agent routing, model calls, execution failures and performance. Both required trace links were publicly shared.

| Trace | Description | Evidence |
|---|---|---|
| Successful | Customer asks the standard inspection charge; LangGraph routes through the Detail and RAG agents | [View successful RAG trace](https://aws.smith.langchain.com/public/a9bba762-df2d-46c4-97b0-4d899400f0d0/r/01a2bd1e-e6cc-70b6-ae48-5a0f667ee73b?start_time=2026-12-28T14%3A47%3A28.713136Z) |
| Failed | Intentional invalid workflow entry action, producing a ValueError | [View failed workflow trace](https://aws.smith.langchain.com/public/c6656419-bd54-4ce9-839f-dfddd1d3bac9/r/01a2b694-fc3e-7a7a-983a-6f908fda6ada?start_time=2026-12-27T08%3A19%3A06.942827Z) |

The successful trace demonstrates model invocation, structured parsing and conditional routing to RAG. The failed trace demonstrates rejection of an unsupported workflow action (`invalid_workflow_action`), not an unplanned production outage. Public sharing was confirmed in LangSmith; verify that the links remain accessible before review.

## Sample dataset

[`data/conversation_samples.jsonl`](data/conversation_samples.jsonl) contains ten labelled synthetic examples. The assignment requires Hindi or English replies paired with structured JSON outputs for detail extraction. Review the records against the current extraction schema before submission; no model fine-tuning is required or claimed.

## Project structure

```text
RepairFlow-AI/
├── backend/
│   ├── app/
│   │   ├── agents/
│   │   ├── api/
│   │   ├── database/
│   │   ├── graph/
│   │   ├── models/
│   │   ├── repositories/
│   │   ├── schemas/
│   │   └── services/
│   ├── migrations/
│   └── tests/
├── frontend/
│   └── src/
├── data/
│   ├── conversation_samples.jsonl
│   └── knowledge_base/
├── docs/
└── scripts/
```

## Submission documentation

- [Architecture and integration overview](docs/architecture.md)
- [Agent workflow diagram](docs/agent_workflow.md)
- [Database design](docs/database_design.md)
- [Testing report](docs/testing_report.md)
- [Demo guide](docs/demo_guide.md)
- [Assignment compliance and gaps](docs/assignment_compliance.md)

## Limitations and security

- Calls are text simulations with mock data; no live telephony or speech adapter is implemented.
- The external booking-platform webhooks are a proposed integration design.
- Authentication, authorization, production-grade monitoring, deployment hardening and secure external integrations would be necessary for production use.
- Fresh frontend build checks passed; full interaction regression testing remains incomplete.
- Do not commit actual `.env` files, credentials, local database files, virtual environments, dependencies or generated build output. Review staged files before Git commits. Never publish sensitive trace data.
- Source code was pushed to the GitHub repository; the documentation update and any subsequent fixes should be committed separately.

---

Developed by **Bishnu Sah** · [GitHub](https://github.com/bishnu-sah)

Built as a practical demonstration of stateful agentic AI, retrieval-augmented generation and reliable backend business workflows.
