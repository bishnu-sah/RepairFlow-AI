from datetime import datetime, timezone
from uuid import uuid4

from pymongo import ASCENDING, DESCENDING

from app.database.mongodb import get_mongo_db


class AuditService:

    @staticmethod
    def initialize_indexes():

        db = get_mongo_db()

        collections = [
            "call_transcripts",
            "extracted_details",
            "decision_logs",
            "escalation_logs",
            "agent_execution_logs"
        ]

        for collection_name in collections:

            collection = db[collection_name]

            collection.create_index(
                [("event_id", ASCENDING)],
                unique=True
            )

            collection.create_index([
                ("session_id", ASCENDING),
                ("created_at", DESCENDING)
            ])

            collection.create_index([
                ("visit_id", ASCENDING)
            ])

        db.escalation_logs.create_index([
            ("status", ASCENDING),
            ("priority", ASCENDING)
        ])

    @staticmethod
    def save_document(
        collection_name: str,
        session_id: str,
        visit_id: int,
        data: dict,
        event_id: str | None = None
    ):

        db = get_mongo_db()

        event_id = event_id or str(uuid4())

        document = {
            **data,
            "event_id": event_id,
            "session_id": session_id,
            "visit_id": visit_id,
            "created_at": datetime.now(timezone.utc)
        }

        collection = db[collection_name]

        collection.update_one(
            {"event_id": event_id},
            {"$setOnInsert": document},
            upsert=True
        )

        return event_id

    @staticmethod
    def save_transcript(
        session_id: str,
        visit_id: int,
        speaker: str,
        message: str,
        language: str = "en",
        event_id: str | None = None
    ):

        if speaker not in ("customer", "agent"):
            raise ValueError("Invalid speaker")

        return AuditService.save_document(
            collection_name="call_transcripts",
            session_id=session_id,
            visit_id=visit_id,
            data={
                "speaker": speaker,
                "message": message,
                "language": language
            },
            event_id=event_id
        )

    @staticmethod
    def save_extracted_details(
        session_id: str,
        visit_id: int,
        extracted_data: dict,
        event_id: str | None = None
    ):

        return AuditService.save_document(
            collection_name="extracted_details",
            session_id=session_id,
            visit_id=visit_id,
            data={
                "agent": "detail_agent",
                "extracted_data": extracted_data
            },
            event_id=event_id
        )

    @staticmethod
    def save_decision(
        session_id: str,
        visit_id: int,
        decision: str,
        reason: str,
        result: dict,
        event_id: str | None = None
    ):

        return AuditService.save_document(
            collection_name="decision_logs",
            session_id=session_id,
            visit_id=visit_id,
            data={
                "agent": "decision_agent",
                "decision": decision,
                "reason": reason,
                "result": result
            },
            event_id=event_id
        )

    @staticmethod
    def save_escalation(
        session_id: str,
        visit_id: int,
        reason: str,
        priority: str = "normal",
        event_id: str | None = None
    ):

        return AuditService.save_document(
            collection_name="escalation_logs",
            session_id=session_id,
            visit_id=visit_id,
            data={
                "reason": reason,
                "priority": priority,
                "status": "pending",
                "requires_human": True
            },
            event_id=event_id
        )

    @staticmethod
    def save_agent_execution(
        session_id: str,
        visit_id: int,
        agent_name: str,
        status: str,
        duration_ms: float = 0,
        error: str | None = None,
        event_id: str | None = None
    ):

        return AuditService.save_document(
            collection_name="agent_execution_logs",
            session_id=session_id,
            visit_id=visit_id,
            data={
                "agent_name": agent_name,
                "status": status,
                "duration_ms": duration_ms,
                "error": error
            },
            event_id=event_id
        )

    @staticmethod
    def get_session_transcript(session_id: str):

        db = get_mongo_db()

        return list(
            db.call_transcripts.find(
                {"session_id": session_id},
                {"_id": 0}
            ).sort([
                ("created_at", ASCENDING),
                ("_id", ASCENDING)
            ])
        )

    @staticmethod
    def get_decision_logs(visit_id: int):

        db = get_mongo_db()

        return list(
            db.decision_logs.find(
                {"visit_id": visit_id},
                {"_id": 0}
            ).sort("created_at", DESCENDING)
        )

    @staticmethod
    def get_pending_escalations():

        db = get_mongo_db()

        return list(
            db.escalation_logs.find(
                {
                    "requires_human": True,
                    "status": "pending"
                },
                {"_id": 0}
            ).sort("created_at", ASCENDING)
        )