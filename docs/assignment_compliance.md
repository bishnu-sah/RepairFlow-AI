# Assignment Compliance Map

## Source status

The original Shramii AI/ML internship assignment PDF was not available in the repository or the files provided for this review. This map records verifiable project evidence and the requested submission deliverables. It is not a claim that every requirement in the original PDF has been checked.

## Verifiable requirement map

| Requirement area | Evidence in this project | Status and limitation |
|---|---|---|
| Conversational workflow | LangGraph graph, typed state, calling/detail/RAG/decision/human-review nodes in `backend/app/graph` and `backend/app/agents` | Implemented. Current customer interaction is text simulation; live telephony is not implemented. |
| Intent and call response handling | Calling service and call workflow endpoints; DTMF, text, no-answer and slot-selection request types | Implemented for simulation. The original PDF’s precise intent list cannot be compared. |
| Detail extraction and clarification | Detail Agent and extraction service; workflow state includes clarification count and extracted fields | Implemented. Exact assignment acceptance criteria unavailable. |
| Knowledge-grounded answers | RAG service, knowledge loader, FAQ/price-list sources, Qdrant vector store | Implemented in code. Provider and vector service availability are environment-dependent. |
| Scheduling and waiting list | Decision/scheduling/waiting-list services, PostgreSQL models and API routes | Implemented; covered by existing service tests. |
| Human escalation | Human-review agent, persisted review task and resume/resolution routes | Implemented. Operator actions are exposed through the API/UI. |
| Persistence | PostgreSQL business tables and Postgres LangGraph checkpointer; MongoDB audit collections | Implemented in source. Runtime readiness depends on configured services. |
| API and frontend | FastAPI `/api/v1`; React/TypeScript/Vite client; phase 4.1/4.2 frontend build | Implemented. See `docs/testing_report.md` for current build result. |
| Ten conversation examples | `data/conversation_samples.jsonl` | Added for this submission. All records are explicitly synthetic and are not production transcripts. |
| Architecture, workflow, database, testing and demo docs | `docs/architecture.md`, `docs/agent_workflow.md`, `docs/database_design.md`, `docs/testing_report.md`, `docs/demo_guide.md` | Added. |
| LangSmith evidence | Config helper and opt-in scripts in `backend/tests/test_langsmith.py` and `test_agent_tracing.py` | Code exists; no actual trace result or trace URL was available in evidence during this review. Do not claim traces were submitted. |
| Original assignment compliance | Original PDF | Unverified because source PDF is missing. |

## Known submission gaps

1. Obtain the original assignment PDF and reconcile its exact mandatory requirements against this map.
2. If the assignment requires live voice calling, provide a telephony integration; the present app explicitly simulates calls as text and the repository contains Twilio settings but no live adapter.
3. If LangSmith evidence is mandatory, run the opt-in trace harness with an authorized key and retain actual successful and expected-failure run links or export. No URL is invented here.
4. Confirm any provider/API-key requirements from the assignment. The application has configurable Gemini settings, but no secret is included in the submission.

No backend business logic, database contents, or LangGraph checkpoints were changed to produce this map.
