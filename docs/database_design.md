# Database Design

RepairFlow AI uses PostgreSQL for operational state and LangGraph checkpoints, MongoDB for audit records, and Qdrant for retrieval vectors. These are distinct responsibilities: Mongo audit records do not replace relational appointment state, and Qdrant payloads do not replace source documents.

## PostgreSQL relationships

The SQLAlchemy models and initial Alembic migration define these principal relationships:

```mermaid
erDiagram
  CUSTOMERS ||--o{ VISITS : requests
  CUSTOMERS ||--o{ WAITING_LIST : joins
  TECHNICIANS ||--o{ TECHNICIAN_SLOTS : owns
  VISITS ||--o{ CALL_RESPONSES : receives
  VISITS ||--o| FINAL_SCHEDULE : assigned
  TECHNICIAN_SLOTS ||--o| FINAL_SCHEDULE : allocated
  VISITS ||--o{ HUMAN_REVIEW_TASKS : escalates
```

`final_schedule.visit_id` and `slot_id` are each unique, enforcing at most one assignment for a visit and at most one visit per slot. `call_responses.event_id` is unique for event idempotency. Slots also have a unique technician/date/start tuple and a check that end time is later than start time. Visit, waiting-list and review status values are constrained by checks in the migration.

The Postgres LangGraph checkpointer stores thread snapshots in its checkpointer-owned tables. Application business tables are created by the Alembic migration; the LangGraph checkpointer setup runs during application startup. Do not drop either set of tables to prepare a demo.

## Example PostgreSQL records

The following is a synthetic shape for documentation. These values are not asserted to exist in the current database:

```sql
-- customers
INSERT INTO customers
  (id, name, phone, address, preferred_language, do_not_call)
VALUES
  (900001, 'Synthetic Customer', 'SYNTH-CUST-001',
   'Example address', 'en', false);

-- visits; customer_id references customers.id
INSERT INTO visits
  (id, customer_id, appliance_type, visit_date, status, urgency)
VALUES
  (900101, 900001, 'AC', DATE '2099-01-01', 'booked', 'normal');

-- read-only relationship check; substitute an existing/synthetic visit id.
SELECT v.id AS visit_id, c.name, v.appliance_type, v.visit_date, v.status
FROM visits AS v
JOIN customers AS c ON c.id = v.customer_id
ORDER BY v.visit_date, v.id;
```

For a safe live verification, prefer `SELECT` queries and the read-only API. This query summarizes counts without changing records:

```sql
SELECT
  (SELECT count(*) FROM customers) AS customers,
  (SELECT count(*) FROM visits) AS visits,
  (SELECT count(*) FROM technician_slots) AS slots,
  (SELECT count(*) FROM waiting_list) AS waiting_entries,
  (SELECT count(*) FROM human_review_tasks) AS review_tasks;
```

## MongoDB audit collections

`AuditService` writes to `call_transcripts`, `extracted_details`, `decision_logs`, `escalation_logs`, and `agent_execution_logs`. Each audit document contains `event_id`, `session_id`, `visit_id`, and UTC `created_at` plus collection-specific fields. A unique `event_id` index and session/time and visit indexes are initialized by the audit service.

Synthetic example transcript document (not a live record):

```javascript
{
  event_id: "synthetic-event-001:customer",
  session_id: "synthetic-session-001",
  visit_id: 900101,
  speaker: "customer",
  message: "I confirm the appointment.",
  language: "en",
  created_at: ISODate("2099-01-01T10:00:00Z")
}
```

Useful read-only verification queries:

```javascript
db.call_transcripts.find(
  { session_id: "<session-id>" },
  { _id: 0 }
).sort({ created_at: 1 })

db.agent_execution_logs.find(
  { visit_id: <visit-id> },
  { _id: 0, agent_name: 1, status: 1, error: 1, created_at: 1 }
).sort({ created_at: -1 }).limit(20)
```

The API audit-query service serializes MongoDB ObjectIds and datetimes for JSON responses. MongoDB writes are made by agent/service paths and are not part of the same PostgreSQL transaction.

## Qdrant knowledge vectors

The configured collection is initialized with the configured embedding dimension (default 768) and cosine distance. Knowledge documents are loaded from the repository knowledge base by `KnowledgeLoader`; `scripts/ingest_knowledge.py` creates deterministic UUID-based IDs, adds documents, reports vector count and runs a sample semantic search. The script writes to Qdrant and may call a provider, so it is a demo operation, not a read-only verification command.

## Database safety

Do not run destructive database resets, migrations that downgrade schema, seed scripts against a valued database, or checkpointer deletion for submission documentation. Use the local demo Compose services and inspect the target-date records before running the additive demo preparation script.
