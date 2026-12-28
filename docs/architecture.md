# RepairFlow AI Architecture

RepairFlow AI separates HTTP transport, workflow orchestration, business services, and persistence. FastAPI validates API requests and delegates session operations to a compiled LangGraph. Agents call domain services rather than treating database writes as prompt output. PostgreSQL is authoritative for operational entities and persistent graph checkpoints; MongoDB stores append-oriented audit events; Qdrant serves semantic knowledge retrieval.

## Integration diagram

```mermaid
flowchart LR
  C[Customer or operator] --> UI[React and TypeScript UI]
  UI -->|HTTP JSON| API[FastAPI API v1]
  API --> CW[Call workflow service]
  CW --> G[LangGraph orchestration]
  G --> CA[Calling Agent]
  G --> DA[Detail Agent]
  G --> RA[RAG Agent]
  G --> DCA[Decision Agent]
  G --> HA[Human Review Agent]
  DA --> LLM[Gemini model and extraction]
  RA --> EMB[Embedding provider]
  EMB --> Q[(Qdrant knowledge vectors)]
  RA --> Q
  CA --> SVC[Domain services and repositories]
  DA --> SVC
  DCA --> SVC
  HA --> SVC
  SVC --> P[(PostgreSQL business records)]
  G --> CP[(PostgreSQL LangGraph checkpoints)]
  CA --> M[(MongoDB audit collections)]
  DA --> M
  RA --> M
  DCA --> M
  HA --> M
  API --> OBS[Optional LangSmith tracing]
```

The diagram describes configured code paths, not a live deployment topology. LangSmith is disabled by default. The frontend uses a text simulation and does not place telephone calls.

## Runtime boundaries

- `backend/app/main.py` owns FastAPI startup and shutdown, CORS, readiness and versioned router registration.
- `backend/app/api/v1/endpoints` implements route-level validation and HTTP status mapping.
- `backend/app/services` contains workflow, scheduling, review, audit and RAG service operations.
- `backend/app/repositories` holds database query/write helpers.
- `backend/app/graph` defines typed state, routing, graph assembly, checkpoints and human interrupts.
- `backend/app/agents` supplies the graph node behavior.
- `frontend/src/api.ts` is the frontend HTTP client; `App.tsx` and `CallStudio.tsx` render operations screens.

## Technology and data flow

The API is Python/FastAPI with Pydantic schemas and SQLAlchemy. The graph uses LangGraph and can be built with an injected checkpointer; application startup uses `PostgresSaver`. MongoDB audit writes are separate from relational transactions, and agent code records failures rather than representing an audit write as guaranteed. RAG uses the configured embedding model and a Qdrant collection with a configured dimension and cosine distance validation.

Session API calls use persistent thread identifiers. The graph state contains session and visit identity, conversation messages, current intent, extracted details, retrieval results, scheduling decisions and human-review information. Request `event_id` and replay validation protect response processing from duplicate or conflicting submissions.

## Configuration and operations

Environment variable names and local commands are documented in the root [README](../README.md). Local infrastructure is declared in `docker-compose.yml`. Use `/ready` to inspect PostgreSQL, MongoDB, Qdrant and graph readiness; `/health` only reports application health. Readiness does not prove model-provider access or a successful LangSmith trace.

## Security notes

Keep real values in ignored environment files. Never ship `backend/.env`, `.venv`, `node_modules`, database files, or provider keys. Vite variables are public client configuration. The local Docker Compose password is development-only.
