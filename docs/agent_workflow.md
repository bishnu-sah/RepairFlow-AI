# Agent Workflow

The graph receives a persisted session state, routes to a node based on `next_action`, and returns either a terminal status, a wait-for-customer action, or a human interrupt. A later customer response or operator resolution resumes the same session thread. Agent transitions are defined in `backend/app/graph/builder.py` and `router.py`.

## Workflow diagram

```mermaid
stateDiagram-v2
  [*] --> EntryRouter
  EntryRouter --> CallingAgent: start_call / await_response / retry
  EntryRouter --> DetailAgent: await_details
  EntryRouter --> RAGAgent: rag_query
  EntryRouter --> DecisionAgent: await_slot_selection
  EntryRouter --> HumanReviewAgent: human_review
  EntryRouter --> [*]: end_call / ignore

  CallingAgent --> DetailAgent: confirm or reschedule details needed
  CallingAgent --> DecisionAgent: cancellation or decision action
  CallingAgent --> HumanReviewAgent: escalation
  CallingAgent --> [*]: await_response / retry_later / end_call

  DetailAgent --> RAGAgent: customer asks supported service question
  DetailAgent --> DecisionAgent: details complete
  DetailAgent --> HumanReviewAgent: urgent, opt-out or unresolved case
  DetailAgent --> [*]: await_details

  RAGAgent --> DetailAgent: return to original appointment intent
  RAGAgent --> HumanReviewAgent: missing knowledge / escalation
  RAGAgent --> [*]: await_details / end_call

  DecisionAgent --> HumanReviewAgent: requires operator review
  DecisionAgent --> [*]: await_slot_selection / end_call

  HumanReviewAgent --> HumanInterrupt: await_human_review
  HumanReviewAgent --> [*]: end_call
  HumanInterrupt --> HumanResolution: authorized operator action
  HumanResolution --> [*]
```

## Node responsibilities

| Node | Responsibility and persisted results |
|---|---|
| Calling Agent | Emits the English/Hindi simulation prompt; processes DTMF/no-answer events via `CallingService`; updates intent, call status and conversation. |
| Detail Agent | Uses extraction service for repair details; tracks clarification count; routes questions to RAG and safety/manual cases to review. |
| RAG Agent | Queries `RAGService`, returns retrieval context/source identifiers and answer-found status, or escalates when required knowledge is unavailable. |
| Decision Agent | Applies confirmation, cancellation, reschedule, matching, slot allocation and waiting-list rules through existing services. |
| Human Review Agent | Records escalation/task metadata and requests the graph interrupt. |
| Human interrupt/resolution | Suspends for a human response and resumes the persisted state through a guarded resolution service. |

## Session lifecycle

1. `POST /api/v1/calls/start` initializes a session for a visit and records a graph checkpoint.
2. `POST /api/v1/calls/{session_id}/respond` accepts one of the schema-supported response types: DTMF, text, no-answer, or slot selection. Duplicate event IDs with the same payload are idempotent; conflicting reuse is rejected.
3. The graph router uses `next_action` to select a node or stop at an external interaction boundary. It does not poll or generate customer responses by itself.
4. `GET /api/v1/calls/{session_id}` reads persisted session state. Audit endpoints read MongoDB events separately.
5. Human-review assign/resolve routes operate on an escalation and resume the graph through the existing backend service.

## State and failure behavior

`AgentState` is a TypedDict in `backend/app/graph/state.py`. Conversation messages carry speaker, message and language. Relevant fields include `intent`, `appointment_intent`, `extracted_details`, `rag_source_ids`, `available_slots`, `decision`, `requires_human`, `human_task_id`, `next_action` and `workflow_status`.

Routing rejects unsupported actions with `ValueError`. Model/provider, service, and audit failures are handled by their node/service paths and can be returned as workflow errors or human-review conditions. Exact runtime behavior depends on provider availability and current operational records; this document is not evidence of a live model run.
