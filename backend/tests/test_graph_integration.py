from contextlib import contextmanager
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import select

from app.database.postgresql import SessionLocal

from app.graph.builder import build_graph
from app.graph.state import create_initial_state

from app.models import (
    Customer,
    Visit,
    FinalSchedule
)


@contextmanager
def isolated_database():

    with SessionLocal() as db:

        transaction = db.begin()

        @contextmanager
        def test_transaction():

            with db.begin_nested():

                yield db

        try:

            with (
                patch(
                    "app.agents.calling_agent."
                    "SessionLocal.begin",
                    side_effect=test_transaction
                ),

                patch(
                    "app.agents.decision_agent."
                    "SessionLocal.begin",
                    side_effect=test_transaction
                ),

                patch(
                    "app.agents.human_review_agent."
                    "SessionLocal.begin",
                    side_effect=test_transaction
                )
            ):

                yield db

        finally:

            if transaction.is_active:

                transaction.rollback()


def print_state(title, state):

    print("\n" + "=" * 60)

    print(title)

    print("=" * 60)

    print(
        "Current Agent:",
        state.get("current_agent")
    )

    print(
        "Intent:",
        state.get("intent")
    )

    print(
        "Appointment Intent:",
        state.get("appointment_intent")
    )

    print(
        "Next Action:",
        state.get("next_action")
    )

    print(
        "Workflow Status:",
        state.get("workflow_status")
    )

    print(
        "Agent Response:",
        state.get("agent_response")
    )

    print(
        "Requires Human:",
        state.get("requires_human")
    )

    print(
        "Errors:",
        state.get("errors", [])
    )


def main():

    # Create a fresh graph and checkpointer
    graph = build_graph()

    session_id = f"integration-{uuid4()}"

    config = {
        "configurable": {
            "thread_id": session_id
        },
        "recursion_limit": 25
    }

    # Mock MongoDB audit writes.
    # Gemini, Qdrant and PostgreSQL remain real.
    with (
        patch(
            "app.services.audit_service."
            "AuditService.save_transcript"
        ),

        patch(
            "app.services.audit_service."
            "AuditService.save_extracted_details"
        ),

        patch(
            "app.services.audit_service."
            "AuditService.save_decision"
        ),

        patch(
            "app.services.audit_service."
            "AuditService.save_escalation"
        ),

        patch(
            "app.services.audit_service."
            "AuditService.save_agent_execution"
        ),

        isolated_database() as db
    ):

        visit = db.get(Visit, 1)

        assert visit is not None

        assert visit.status == "booked"

        customer = db.get(
            Customer,
            visit.customer_id
        )

        assert customer is not None

        assert customer.do_not_call is False

        original_schedule = db.scalar(
            select(FinalSchedule).where(
                FinalSchedule.visit_id == visit.id
            )
        )

        assert original_schedule is not None

        original_slot_id = original_schedule.slot_id

        # =====================================
        # STEP 1: Start the call
        # =====================================

        initial_state = create_initial_state(
            session_id=session_id,
            visit_id=visit.id,
            customer_id=customer.id,
            customer_name=customer.name,
            phone=customer.phone,
            language="en"
        )

        initial_state["event_id"] = (
            f"{session_id}:start"
        )

        result = graph.invoke(
            initial_state,
            config=config
        )

        print_state("STEP 1: Start Call", result)

        assert (
            result["current_agent"]
            == "calling_agent"
        )

        assert (
            result["next_action"]
            == "await_response"
        )

        print("Call initialization: PASSED")

        # =====================================
        # STEP 2: Customer presses 1
        # =====================================

        result = graph.invoke(
            {
                "dtmf_input": "1",
                "no_answer": False,
                "event_id": f"{session_id}:keypad"
            },
            config=config
        )

        print_state(
            "STEP 2: Customer Confirms",
            result
        )

        assert (
            result["current_agent"]
            == "detail_agent"
        )

        assert (
            result["appointment_intent"]
            == "confirm"
        )

        assert (
            result["next_action"]
            == "await_details"
        )

        print("Calling to Detail routing: PASSED")

        # =====================================
        # STEP 3: Customer asks FAQ
        # =====================================

        result = graph.invoke(
            {
                "customer_input": (
                    "What is the standard "
                    "inspection charge?"
                ),
                "event_id": f"{session_id}:faq"
            },
            config=config
        )

        print_state(
            "STEP 3: Customer Asks FAQ",
            result
        )

        assert (
            result["current_agent"]
            == "rag_agent"
        )

        assert result["rag_answer_found"] is True

        assert "299" in result["rag_answer"]

        assert len(result["rag_source_ids"]) > 0

        assert (
            result["appointment_intent"]
            == "confirm"
        )

        assert (
            result["next_action"]
            == "await_details"
        )

        print(
            "RAG routing and intent preservation: PASSED"
        )

        print(
            "RAG Answer:",
            result["rag_answer"]
        )

        print(
            "RAG Sources:",
            result["rag_source_ids"]
        )

        # =====================================
        # STEP 4: Customer provides details
        # =====================================

        result = graph.invoke(
            {
                "customer_input": (
                    "I confirm my AC appointment. "
                    "My AC is not cooling. "
                    "My landmark is SBI Bank. "
                    f"The visit date is {visit.visit_date}. "
                    "My preferred slot is "
                    "09:00-11:00."
                ),
                "event_id": f"{session_id}:details"
            },
            config=config
        )

        print_state(
            "STEP 4: Customer Provides Details",
            result
        )

        print(
            "Extracted Details:",
            result.get("extracted_details")
        )

        print(
            "Decision:",
            result.get("decision")
        )

        print(
            "Decision Result:",
            result.get("decision_result")
        )

        assert (
            result["current_agent"]
            == "decision_agent"
        )

        assert result["details_complete"] is True

        assert result["decision"] == "confirm"

        assert (
            result["workflow_status"]
            == "completed"
        )

        assert result["requires_human"] is False

        print("Detail to Decision routing: PASSED")

        # =====================================
        # STEP 5: Verify PostgreSQL
        # =====================================

        db.expire_all()

        updated_visit = db.get(
            Visit,
            visit.id
        )

        assert updated_visit.status == "scheduled"

        assert updated_visit.problem_description

        schedule = db.scalar(
            select(FinalSchedule).where(
                FinalSchedule.visit_id == visit.id
            )
        )

        assert schedule is not None

        assert schedule.slot_id == original_slot_id

        print("PostgreSQL scheduling verification: PASSED")

        # =====================================
        # STEP 6: Verify checkpoint state
        # =====================================

        checkpoint = graph.get_state(config)

        assert (
            checkpoint.values["workflow_status"]
            == "completed"
        )

        assert (
            checkpoint.values["session_id"]
            == session_id
        )

        assert len(checkpoint.next) == 0

        print("LangGraph checkpoint verification: PASSED")

        # =====================================
        # STEP 7: Verify conversation history
        # =====================================

        conversation = result.get(
            "conversation",
            []
        )

        assert len(conversation) > 0

        assert any(
            item["speaker"] == "customer"
            for item in conversation
        )

        assert any(
            item["speaker"] == "agent"
            for item in conversation
        )

        print("\nCONVERSATION HISTORY")

        print("-" * 60)

        for message in conversation:

            print(
                f"{message['speaker'].upper()}: "
                f"{message['message']}"
            )

        print("\nConversation state: PASSED")

    print("\n" + "=" * 60)

    print("ALL 7 GRAPH INTEGRATION CHECKS PASSED")

    print("Test database changes rolled back")

    print("=" * 60)


if __name__ == "__main__":

    main()