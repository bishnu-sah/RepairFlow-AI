<div align="center">

<img src="docs/assets/repairflow-hero.gif" alt="RepairFlow AI — animated voice agent operations dashboard" width="100%" />

# RepairFlow AI

**An agentic AI system for appliance repair appointment confirmation, knowledge-grounded conversations, and technician scheduling.**

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-API-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-Orchestration-6655CC?style=for-the-badge)](https://github.com/langchain-ai/langgraph)
[![Gemini](https://img.shields.io/badge/Gemini-LLM-4285F4?style=for-the-badge&logo=google&logoColor=white)](https://ai.google.dev/)

[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?style=flat-square&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![MongoDB](https://img.shields.io/badge/MongoDB-7-47A248?style=flat-square&logo=mongodb&logoColor=white)](https://www.mongodb.com/)
[![Qdrant](https://img.shields.io/badge/Qdrant-Vector%20Search-DC244C?style=flat-square)](https://qdrant.tech/)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=flat-square&logo=docker&logoColor=white)](https://www.docker.com/)
[![LangSmith](https://img.shields.io/badge/LangSmith-Tracing-A78BFA?style=flat-square)](https://smith.langchain.com/)

[Architecture](#architecture) · [Features](#features) · [Quick start](#quick-start) · [API reference](#api-reference) · [Testing](#testing-and-evidence) · [Roadmap](#roadmap)

</div>

---

## The problem

A home appliance repair company has **10 appointments tomorrow, 3 technicians and 4 customers on a waiting list**. Unconfirmed visits can waste technician time, while cancellations leave valuable slots empty.

RepairFlow AI simulates customer calls, collects repair information, answers supported questions, and updates the schedule using validated business rules. Unclear requests and urgent safety issues are handed off to a human operator.

> This project uses mock customers, mock pricing and text-based call simulation. It does not place real phone calls. The backend is a production-oriented assignment prototype, not a hardened production deployment.

## Features

- **Calling agent:** handles keypad inputs 1 / 2 / 3, invalid keys, unanswered calls, retry limits and do-not-call preferences.
- **Detail agent:** extracts appliance issues, address landmarks, dates, preferred slots and urgency from English, Hindi or Hinglish text.
- **RAG:** retrieves relevant mock FAQ and price-list content from Qdrant and generates grounded answers; unknown answers are escalated.
- **Decision agent:** applies scheduling rules, confirms or cancels visits, checks availability, reschedules and identifies waiting-list candidates.
- **Human in the loop:** creates review tasks, interrupts the LangGraph workflow, persists state and resumes with validated operator input.
- **Database integrity:** unique schedule constraints, transaction rollback, customer/visit ownership validation and duplicate-event protection.
- **Audit & observability:** MongoDB event documents, PostgreSQL checkpoints and LangSmith traces.
- **REST API:** versioned endpoints for call simulation, customers, visits, technicians, schedules, escalations and audit logs.

## Architecture

<div align="center">
<img src="docs/assets/agent-workflow.gif" alt="Animated graph: calling, detail, RAG, decision, human review and data stores" width="100%" />
</div>

The illustration is a simplified view. The actual graph uses conditional routes, checkpointed state and a human interrupt/resolution node.

```mermaid
flowchart TD
    UI["Call simulator / FastAPI"] --> C["Calling agent"]
    C -->|"Confirm / reschedule"| D["Detail agent"]
    C -->|"Cancel"| S["Decision agent"]
    C -->|"Retry limit / unclear"| H["Human review"]
    C -->|"Retry / no answer"| P["Await next event"]
    D -->|"FAQ question"| R["RAG agent"]
    R <-->|"Semantic retrieval"| Q[("Qdrant FAQ + prices")]
    R -->|"Grounded answer"| D
    R -->|"Unknown / failure"| H
    D -->|"Complete details or cancellation"| S
    D -->|"Urgent / unclear"| H
    D -->|"Missing details"| P
    S -->|"Transactional updates"| PG[("PostgreSQL")]
    S -->|"Needs operator"| H
    H --> I["Interrupt / persist"]
    I -->|"Operator resolution"| HR["Human resolution"]
    HR --> PG
    S --> E["Completed / next action"]
    HR --> E
    G["LangGraph state + checkpoints"] -.-> C
    G -.-> D
    G -.-> R
    G -.-> S
    G -.-> H
    G -.-> PG
    C -.-> M[("MongoDB audit logs")]
    D -.-> M
    S -.-> M
    H -.-> M
    G -.-> L["LangSmith traces"]
```

### How agents communicate

Agents do not call one another directly. Each LangGraph node receives the shared `AgentState`, returns state updates, and the router selects the next node. A checkpoint stores state between API requests, so a conversation can continue after a server restart.

| Agent / component | Input | Output |
|---|---|---|
| Calling | Keypad response / no answer | Intent, status, next action |
| Detail | Customer text + existing intent | Structured details, urgency, clarification |
| RAG | Customer question | Grounded answer, source IDs, escalation flag |
| Decision | Intent, extracted details, available slots | Decision, reason, booking result |
| Human review | Urgent or unresolved case | Review task, interrupted workflow |
| Human resolution | Operator action | Validated result / manual follow-up |

## Technology stack

| Layer | Technology | Purpose |
|---|---|---|
| API | FastAPI, Uvicorn, Pydantic | REST endpoints and request validation |
| Agent orchestration | LangGraph | State, conditional routing, interrupts and resume |
| LLM integration | LangChain + Google Gemini | Prompts and structured extraction |
| Semantic search | Gemini embeddings + Qdrant | Retrieve mock service FAQ / pricing |
| Relational data | PostgreSQL, SQLAlchemy, Psycopg, Alembic | Bookings, schedules, migrations, checkpoints |
| Document data | MongoDB | Transcripts, extraction results, audit logs |
| Monitoring | LangSmith | Successful and failed run traces |
| Infrastructure | Docker Compose | Local database services |
| Testing | Python, pytest, PowerShell | Unit, integration and API checks |

## Data architecture

| Database | Why it is used |
|---|---|
| PostgreSQL | Booking data is relational and requires foreign keys, unique constraints, transactions and consistent slot allocation. |
| MongoDB | Transcripts and agent execution events have flexible document structures; keeping them separately makes audit queries easier. |
| Qdrant | Semantic similarity search over embedded FAQ and pricing documents. It is not the source of booking truth. |

**PostgreSQL application tables**

`customers` · `visits` · `technicians` · `technician_slots` · `waiting_list` · `call_responses` · `final_schedule` · `human_review_tasks`

LangGraph also maintains its own checkpoint tables. The unique `final_schedule.slot_id` and `final_schedule.visit_id` constraints enforce one final allocation per slot and visit. The scheduling service validates eligible slots and updates bookings transactionally. Preventing overlapping time ranges outside the predefined slot grid is a further production requirement.

**Tomorrow's assigned schedule by technician**

```sql
SELECT
    t.name AS technician,
    ts.start_time,
    ts.end_time,
    v.id AS visit_id,
    c.name AS customer,
    v.appliance_type,
    v.status,
    fs.decision_reason
FROM final_schedule fs
JOIN technician_slots ts ON ts.id = fs.slot_id
JOIN technicians t ON t.id = ts.technician_id
JOIN visits v ON v.id = fs.visit_id
JOIN customers c ON c.id = v.customer_id
WHERE ts.slot_date =
    (CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Kolkata')::date + 1
  AND v.status = 'scheduled'
ORDER BY t.name, ts.start_time;
```

**MongoDB collections**

`call_transcripts` · `extracted_details` · `decision_logs` · `agent_execution_logs` · `escalation_logs`

Illustrative extraction document (mock data; actual documents may contain additional metadata):

```json
{
  "session_id": "mock-session-001",
  "visit_id": 1,
  "extracted_details": {
    "appliance_type": "AC",
    "problem_description": "not cooling",
    "landmark": "SBI Bank",
    "preferred_slot": "09:00-11:00",
    "urgency": "normal"
  }
}
```

Find pending cases sent to a human:

```javascript
use repairflow_db
db.escalation_logs.find({ requires_human: true, status: "pending" })
```

To view a real persisted mock document during the demo:

```javascript
db.extracted_details.findOne()
```

## Project structure

```text
RepairFlow-AI/
├── backend/
│   ├── app/
│   │   ├── agents/          # Calling, Detail, RAG, Decision, Human review
│   │   ├── api/v1/          # FastAPI routes
│   │   ├── core/            # Settings & observability
│   │   ├── database/        # Database connections
│   │   ├── graph/           # State, routing, checkpointer & interrupts
│   │   ├── models/          # Relational database models
│   │   ├── repositories/    # Data-access layer
│   │   ├── schemas/         # Pydantic contracts
│   │   ├── services/        # Business logic and LLM operations
│   │   └── main.py
│   ├── migrations/
│   ├── tests/
│   └── alembic.ini
├── scripts/                 # Seed, slot assignment, ingestion & checkpoint setup
├── docs/
│   └── assets/              # Animated README visuals
├── docker-compose.yml
├── .gitignore
└── README.md
```

## Quick start

### Prerequisites

- Python 3.12
- Git and Docker Desktop / Docker Compose
- A Google Gemini API key for live extraction and embeddings
- Optional LangSmith API key for trace collection

### 1. Clone and start the databases

```powershell
git clone https://github.com/bishnu-sah/RepairFlow-AI.git
cd RepairFlow-AI
docker compose up -d
docker compose ps
```

### 2. Set up the backend

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Create a local `backend/.env` file (never commit it):

```dotenv
APP_NAME="RepairFlow AI"
APP_ENV=development
DEBUG=true

DATABASE_URL=postgresql+psycopg://repairflow:repairflow_dev@localhost:5433/repairflow_db
MONGODB_URL=mongodb://localhost:27017
MONGODB_DATABASE=repairflow_db

QDRANT_URL=http://localhost:6333
QDRANT_COLLECTION=repair_knowledge_base
EMBEDDING_MODEL=gemini-embedding-001
EMBEDDING_DIMENSIONS=768
RAG_TOP_K=3
RAG_SCORE_THRESHOLD=0.60

GOOGLE_API_KEY=
LLM_MODEL=gemini-3.5-flash-lite

LANGSMITH_TRACING=false
LANGSMITH_API_KEY=
LANGSMITH_PROJECT=repairflow-ai
LANGSMITH_ENDPOINT=https://aws.api.smith.langchain.com

CALL_MODE=simulation
TWILIO_ACCOUNT_SID=
TWILIO_AUTH_TOKEN=
TWILIO_PHONE_NUMBER=
```

Fill in your own API key and choose a Gemini model available to your account. The database password shown is a local development example and must match your Compose configuration. For LangSmith, use the endpoint for your workspace and enable tracing explicitly.

### 3. Initialize mock data and retrieval

From the `backend` directory, run:

```powershell
alembic upgrade head
python ../scripts/seed_database.py
python ../scripts/assign_initial_slots.py
python ../scripts/ingest_knowledge.py
python ../scripts/init_checkpoints.py
```

Run the seed script matching your checkout if its name differs. Initialize on an empty local database; reseeding dates and appointments requires care. Do not run destructive database resets against data you need.

### 4. Run the API

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

| URL | Purpose |
|---|---|
| [Swagger UI](http://127.0.0.1:8001/docs) | Explore and execute endpoints |
| [Health](http://127.0.0.1:8001/health) | Process health |
| [Readiness](http://127.0.0.1:8001/ready) | Database and workflow readiness |
| [OpenAPI JSON](http://127.0.0.1:8001/openapi.json) | API contract |

## API reference

Base URL: `http://127.0.0.1:8001/api/v1`

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/customers` | List customers |
| GET | `/visits/tomorrow` | Tomorrow's visits |
| GET | `/technicians/available-slots` | Eligible free slots |
| GET | `/calls/queue` | Tomorrow's confirmation queue |
| POST | `/calls/start` | Start or retrieve call session |
| POST | `/calls/{session_id}/respond` | Process customer response |
| GET | `/calls/{session_id}` | Restore session state |
| GET | `/schedule/tomorrow` | Final technician schedule |
| GET | `/waiting-list` | Waiting customers |
| GET | `/escalations/pending` | Pending human review tasks |
| POST | `/escalations/{task_id}/assign` | Assign operator |
| POST | `/escalations/{task_id}/resolve` | Resume human review |
| GET | `/logs/session/{session_id}` | Session audit |
| GET | `/dashboard/tomorrow` | Operational summary |

Use OpenAPI for the complete endpoint inventory and exact schemas.

### Example: simulate a confirmation

Open a second PowerShell terminal with the API running. Choose an eligible booked visit from the call queue.

```powershell
$base = "http://127.0.0.1:8001/api/v1"
$queue = Invoke-RestMethod "$base/calls/queue"
$visit = $queue.queue | Select-Object -First 1
$start = @{ visit_id = $visit.visit_id; language = "en" } | ConvertTo-Json
$call = Invoke-RestMethod "$base/calls/start" -Method Post -ContentType "application/json" -Body $start
$session = $call.session_id
$call.agent_response
```

```powershell
$body = @{
    event_id = [guid]::NewGuid().ToString()
    response_type = "dtmf"
    dtmf_input = "1"
} | ConvertTo-Json
$result = Invoke-RestMethod "$base/calls/$session/respond" -Method Post -ContentType "application/json" -Body $body
$result.agent_response
```

Then supply details appropriate to that visit, or ask a known FAQ question such as "What is the standard inspection charge?"

```powershell
$body = @{
    event_id = [guid]::NewGuid().ToString()
    response_type = "text"
    customer_input = "My AC is not cooling. Near SBI Bank. Tomorrow between 9 and 11 AM."
} | ConvertTo-Json
Invoke-RestMethod "$base/calls/$session/respond" -Method Post -ContentType "application/json" -Body $body
```

The final state depends on the original visit, available slots and customer details. Reuse the same event ID only for a retry of the identical payload.

## Testing and evidence

<div align="center">
<img src="docs/assets/backend-metrics.gif" width="100%" alt="Reported backend verification: 37 API paths, 34 passing smoke tests, 3 mock technicians" />
</div>

Development-run results reported during backend verification (not a live CI badge):

| Area | Reported result |
|---|---:|
| API smoke checks | 34 passed |
| Graph integration | 7 passed |
| Persistent HITL integration | 10 passed |
| PostgreSQL checkpoint recovery | 6 passed |
| RAG service | 6 / 6 passed |
| Decision agent | 11 passed |
| Event idempotency | 7 passed |
| API schema validation | 14 passed |

Run selected checks from `backend`:

```powershell
python -m tests.test_agent_state
python -m tests.test_calling_agent
python -m tests.test_detail_agent
python -m tests.test_rag_agent
python -m tests.test_event_idempotency
python -m tests.test_graph_integration
python -m tests.test_hitl_integration
python -m tests.test_agent_tracing
```

Integration tests need local services, mock fixtures and configured model credentials. Some tests deliberately raise simulated API or database errors to verify failure handling. A previously successful smoke run is not a guarantee that a fresh database or modified checkout will pass unchanged.

### Assignment scenarios

| Customer behavior | Intended handling |
|---|---|
| Presses 7 | Record the input, prompt again, and escalate after the configured retry limit |
| No answer | Save the attempt; retry later or end after the limit |
| Confirms then cannot be home | Latest explicit cancellation overrides confirmation; release slot |
| "After lunch, maybe" | Ask for a precise time; hand off if still unclear |
| Requests a full slot | Offer eligible alternatives or escalate; never double-book |
| Burning smell | Urgent safety escalation; suspend automatic scheduling |
| Unknown repair cost | State that the exact price is not known; hand off |
| "Do not call me again" | Persist do-not-call preference; suppress future calls |

These are expected outcomes based on the workflow design and component tests. Run and capture all eight end-to-end scenarios for final assignment evidence.

### LangSmith observability

The development tests produced a successful appointment-confirmation workflow trace and a deliberately failed workflow trace (invalid routing action). To reproduce, configure LangSmith in your local environment and run `python -m tests.test_agent_tracing`. Review the `repairflow-ai` project in LangSmith. Add approved share links for the two specific runs to the submission; no private trace links are embedded here.

## Booking platform integration design

```mermaid
flowchart LR
    B["Existing booking platform"] -->|"Booking sync / API"| A["RepairFlow FastAPI"]
    A --> G["LangGraph workflow"]
    G --> T["Telephony adapter (planned)"]
    T -->|"Signed response webhook (planned)"| A
    G --> P[("PostgreSQL")]
    G --> M[("MongoDB")]
    G --> Q[("Qdrant")]
    G --> H["Operator review"]
    H -->|"Resolve API"| A
    A -->|"Booking status webhook (planned)"| B
```

| Integration | Design |
|---|---|
| Inbound API | Sync bookings, customers and technician availability from the source platform |
| Telephony | Optional future provider adapter with validated webhook signatures; currently simulated |
| Outbound events | Proposed booking updates for confirmation, cancellation, reschedule and human handoff |
| Failure handling | Idempotency keys, bounded retries, durable checkpoints, transactional writes, manual review |
| Security | Authentication, role-based authorization, secret management, consent and sensitive-data redaction before production |
| Reliability | Add durable event/outbox processing, concurrency tests and dead-letter/retry workers before real deployment |

## Roadmap

- [x] Backend agent graph and shared state
- [x] Structured English / Hindi / Hinglish extraction
- [x] RAG with mock FAQ and price list
- [x] PostgreSQL, MongoDB and persistent checkpointing
- [x] Human interruption and resolution workflow
- [x] API smoke checks and LangSmith tracing
- [ ] Consolidated eight-case assignment report and ten JSONL samples
- [ ] Final three-minute demo video and approved trace links
- [ ] Futuristic frontend operations dashboard
- [ ] Real telephony adapter with consent and webhook validation
- [ ] Production authentication, monitoring, concurrency and deployment hardening

---

<div align="center">

**Built by Bishnu Sah**

AI/ML · Agentic AI · RAG · Backend Engineering

[![GitHub](https://img.shields.io/badge/GitHub-bishnu--sah-121826?style=for-the-badge&logo=github&logoColor=white)](https://github.com/bishnu-sah)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-Bishnu%20Sah-0A66C2?style=for-the-badge&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/bishnusah/)

<img src="docs/assets/repairflow-footer.gif" alt="RepairFlow AI — intelligent conversations, reliable schedules" width="100%" />

</div>
