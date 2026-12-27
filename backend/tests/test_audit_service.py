from uuid import uuid4

from app.database.mongodb import get_mongo_db
from app.services.audit_service import AuditService


def main():

    db = get_mongo_db()

    session_id = f"test-{uuid4()}"

    visit_id = 1

    collections = [
        "call_transcripts",
        "extracted_details",
        "decision_logs",
        "escalation_logs",
        "agent_execution_logs"
    ]

    try:

        # Test 1: Create indexes
        AuditService.initialize_indexes()

        print("MongoDB indexes created: PASSED")

        # Test 2: Save agent transcript
        AuditService.save_transcript(
            session_id=session_id,
            visit_id=visit_id,
            speaker="agent",
            message="Please describe your appliance problem."
        )

        # Test 3: Save customer transcript
        event_id = str(uuid4())

        AuditService.save_transcript(
            session_id=session_id,
            visit_id=visit_id,
            speaker="customer",
            message="My AC is not cooling.",
            event_id=event_id
        )

        print("Call transcript storage: PASSED")

        # Test 4: Duplicate event protection
        AuditService.save_transcript(
            session_id=session_id,
            visit_id=visit_id,
            speaker="customer",
            message="My AC is not cooling.",
            event_id=event_id
        )

        count = db.call_transcripts.count_documents({
            "event_id": event_id
        })

        assert count == 1

        print("Duplicate event protection: PASSED")

        # Test 5: Save extracted details
        AuditService.save_extracted_details(
            session_id=session_id,
            visit_id=visit_id,
            extracted_data={
                "appliance_type": "AC",
                "problem": "Not cooling",
                "landmark": "Near SBI Bank",
                "preferred_slot": "09:00-11:00",
                "urgency": "normal"
            }
        )

        assert db.extracted_details.count_documents({
            "session_id": session_id
        }) == 1

        print("Structured JSON storage: PASSED")

        # Test 6: Save decision
        AuditService.save_decision(
            session_id=session_id,
            visit_id=visit_id,
            decision="confirm",
            reason="Customer confirmed existing appointment",
            result={
                "status": "scheduled",
                "technician": "Rahul"
            }
        )

        assert db.decision_logs.count_documents({
            "session_id": session_id
        }) == 1

        print("Decision log storage: PASSED")

        # Test 7: Save escalation
        AuditService.save_escalation(
            session_id=session_id,
            visit_id=visit_id,
            reason="Customer reported burning smell",
            priority="urgent"
        )

        assert db.escalation_logs.count_documents({
            "session_id": session_id
        }) == 1

        print("Human escalation storage: PASSED")

        # Test 8: Save execution log
        AuditService.save_agent_execution(
            session_id=session_id,
            visit_id=visit_id,
            agent_name="detail_agent",
            status="success",
            duration_ms=1250
        )

        assert db.agent_execution_logs.count_documents({
            "session_id": session_id
        }) == 1

        print("Agent execution logging: PASSED")

        # Test 9: Retrieve transcript
        transcript = AuditService.get_session_transcript(
            session_id
        )

        assert len(transcript) == 2

        print("Transcript retrieval: PASSED")

        # Test 10: Retrieve human escalations
        escalations = AuditService.get_pending_escalations()

        assert any(
            item["session_id"] == session_id
            for item in escalations
        )

        print("Human escalation retrieval: PASSED")

        print("-" * 45)
        print("ALL AUDIT SERVICE TESTS PASSED")

    finally:

        # Delete only documents created by this test
        for collection in collections:

            db[collection].delete_many({
                "session_id": session_id
            })

        print("Test documents cleaned up")


if __name__ == "__main__":
    main()