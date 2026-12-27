from datetime import datetime, timezone

from bson import ObjectId

from app.database.mongodb import mongo_db


class AuditQueryService:

    ALLOWED_COLLECTIONS = {
        "call_transcripts",
        "extracted_details",
        "decision_logs",
        "escalation_logs",
        "agent_execution_logs",
    }

    @staticmethod
    def serialize_value(value):

        if isinstance(value, ObjectId):
            return str(value)

        if isinstance(value, datetime):

            if value.tzinfo is None:
                value = value.replace(
                    tzinfo=timezone.utc
                )

            return value.isoformat()

        if isinstance(value, dict):
            return {
                key: AuditQueryService.serialize_value(item)
                for key, item in value.items()
            }

        if isinstance(value, list):
            return [
                AuditQueryService.serialize_value(item)
                for item in value
            ]

        return value

    @staticmethod
    def get_logs(
        collection_name: str,
        session_id: str | None = None,
        visit_id: int | None = None,
        skip: int = 0,
        limit: int = 50,
        ascending: bool = False,
    ) -> dict:

        if collection_name not in (
            AuditQueryService.ALLOWED_COLLECTIONS
        ):
            raise ValueError("Invalid audit collection")

        if skip < 0 or not 1 <= limit <= 200:
            raise ValueError("Invalid pagination values")

        query = {}

        if session_id is not None:
            query["session_id"] = session_id

        if visit_id is not None:
            query["visit_id"] = visit_id

        collection = mongo_db[collection_name]

        total = collection.count_documents(query)

        direction = 1 if ascending else -1

        cursor = (
            collection.find(query)
            .sort([
                ("created_at", direction),
                ("_id", direction),
            ])
            .skip(skip)
            .limit(limit)
        )

        logs = [
            AuditQueryService.serialize_value(document)
            for document in cursor
        ]

        return {
            "total": total,
            "logs": logs,
        }

    @staticmethod
    def get_session_audit(
        session_id: str,
        limit: int = 200,
    ) -> dict:

        transcripts = AuditQueryService.get_logs(
            collection_name="call_transcripts",
            session_id=session_id,
            limit=limit,
            ascending=True,
        )

        decisions = AuditQueryService.get_logs(
            collection_name="decision_logs",
            session_id=session_id,
            limit=limit,
            ascending=True,
        )

        executions = AuditQueryService.get_logs(
            collection_name="agent_execution_logs",
            session_id=session_id,
            limit=limit,
            ascending=True,
        )

        return {
            "session_id": session_id,
            "transcripts": transcripts["logs"],
            "decisions": decisions["logs"],
            "executions": executions["logs"],
        }