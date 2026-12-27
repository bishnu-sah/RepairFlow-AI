from contextlib import contextmanager, ExitStack
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy.orm import Session

from langgraph.types import Command

from app.database.postgresql import engine

from app.models import (
    Customer,
    Visit,
    HumanReviewTask
)

from app.graph.builder import build_graph

from app.graph.state import create_initial_state

from app.graph.checkpointer import checkpoint_context

from app.services.audit_service import AuditService


@contextmanager
def isolated_database():

    connection = engine.connect()

    transaction = connection.begin()

    @contextmanager
    def test_session():

        with Session(
            bind=connection,
            join_transaction_mode="create_savepoint"
        ) as db:

            with db.begin():

                yield db

    try:

        with ExitStack() as stack:

            modules = [
                "app.agents.calling_agent",
                "app.agents.decision_agent",
                "app.agents.human_review_agent",
                "app.graph.human_resolution"
            ]

            for module in modules:

                stack.enter_context(
                    patch(
                        f"{module}.SessionLocal.begin",
                        side_effect=test_session
                    )
                )

            audit_methods = [
                "save_transcript",
                "save_extracted_details",
                "save_decision",
                "save_escalation",
                "save_agent_execution"
            ]

            for method in audit_methods:

                stack.enter_context(
                    patch.object(
                        AuditService,
                        method
                    )
                )

            yield connection

    finally:

        if transaction.is_active:

            transaction.rollback()

        connection.close()

        print(
            "Test database changes rolled back"
        )


def print_state(title, state):

    print("\n" + "=" * 60)

    print(title)

    print("=" * 60)

    print(
        "Current Agent:",
        state.get("current_agent")
    )

    print(
        "Workflow Status:",
        state.get("workflow_status")
    )

    print(
        "Next Action:",
        state.get("next_action")
    )

    print(
        "Requires Human:",
        state.get("requires_human")
    )

    print(
        "Human Task ID:",
        state.get("human_task_id")
    )

    print(
        "Agent Response:",
        state.get("agent_response")
    )

    print(
        "Errors:",
        state.get("errors")
    )


def main():

    session_id = f"hitl-test-{uuid4()}"

    config = {
        "configurable": {
            "thread_id": session_id
        },
        "recursion_limit": 25
    }

    with isolated_database() as connection:

        # Load existing mock customer and visit

        with Session(bind=connection) as db:

            visit = db.get(Visit, 2)

            assert visit is not None

            assert visit.status == "booked"

            customer = db.get(
                Customer,
                visit.customer_id
            )

            assert customer is not None

            assert customer.do_not_call is False

            initial_state = create_initial_state(
                session_id=session_id,
                visit_id=visit.id,
                customer_id=customer.id,
                customer_name=customer.name,
                phone=customer.phone,
                language="en"
            )

        try:

            # =====================================
            # PHASE 1: INTERRUPT WORKFLOW
            # =====================================

            with checkpoint_context() as checkpointer:

                graph = build_graph(
                    checkpointer=checkpointer
                )

                # TEST 1: Start customer call

                initial_state["event_id"] = (
                    f"{session_id}:start"
                )

                result = graph.invoke(
                    initial_state,
                    config=config
                )

                print_state(
                    "STEP 1: Start Customer Call",
                    result
                )

                assert (
                    result["next_action"]
                    == "await_response"
                )

                print("Call initialization: PASSED")

                # TEST 2: Customer confirms

                result = graph.invoke(
                    {
                        "event_id": (
                            f"{session_id}:confirm"
                        ),
                        "dtmf_input": "1",
                        "no_answer": False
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
                    result["next_action"]
                    == "await_details"
                )

                print(
                    "Calling to Detail routing: PASSED"
                )

                # TEST 3: Urgent safety issue

                result = graph.invoke(
                    {
                        "event_id": (
                            f"{session_id}:urgent"
                        ),
                        "customer_input": (
                            "My washing machine has "
                            "a burning smell and smoke "
                            "is coming out."
                        )
                    },
                    config=config
                )

                print_state(
                    "STEP 3: Urgent Safety Detection",
                    result
                )

                assert result["urgency"] == "urgent"

                assert result["requires_human"] is True

                assert (
                    result["escalation_priority"]
                    == "urgent"
                )

                print("Urgent safety detection: PASSED")

                # TEST 4: Human interruption

                assert "__interrupt__" in result

                payload = (
                    result["__interrupt__"][0].value
                )

                task_id = payload["task_id"]

                assert payload["priority"] == "urgent"

                assert payload["thread_id"] == session_id

                print("\nHuman review payload:")

                print(payload)

                print("Human interruption: PASSED")

                # TEST 5: Verify PostgreSQL task

                with Session(bind=connection) as db:

                    task = db.get(
                        HumanReviewTask,
                        task_id
                    )

                    assert task is not None

                    assert task.status == "pending"

                    assert task.priority == "urgent"

                    assert task.thread_id == session_id

                    visit = db.get(
                        Visit,
                        initial_state["visit_id"]
                    )

                    assert visit.status == "human_review"

                print(
                    "PostgreSQL escalation task: PASSED"
                )

                # TEST 6: Persistent suspended state

                checkpoint = graph.get_state(config)

                assert (
                    "human_interrupt"
                    in checkpoint.next
                )

                assert (
                    checkpoint.values["human_task_id"]
                    == task_id
                )

                original_conversation = (
                    checkpoint.values["conversation"]
                )

                print(
                    "Persistent suspended state: PASSED"
                )

                print(
                    "\nClosing first checkpoint pool..."
                )

            # =====================================
            # PHASE 2: RECREATE AND RESUME GRAPH
            # =====================================

            with checkpoint_context() as checkpointer:

                recovered_graph = build_graph(
                    checkpointer=checkpointer
                )

                # TEST 7: Recover suspended workflow

                checkpoint = (
                    recovered_graph.get_state(config)
                )

                assert (
                    "human_interrupt"
                    in checkpoint.next
                )

                assert (
                    checkpoint.values["human_task_id"]
                    == task_id
                )

                assert (
                    checkpoint.values["conversation"]
                    == original_conversation
                )

                print(
                    "Interrupted workflow recovery: PASSED"
                )

                # TEST 8: Submit operator decision

                resolution = {
                    "action": "assign_safety_support",

                    "operator_name": "Test Operator",

                    "notes": (
                        "Urgent safety case reviewed. "
                        "Manual safety assistance required."
                    )
                }

                result = recovered_graph.invoke(
                    Command(resume=resolution),
                    config=config
                )

                print_state(
                    "STEP 4: Human Resolution",
                    result
                )

                assert (
                    result["current_agent"]
                    == "human_resolution"
                )

                assert (
                    result["decision"]
                    == "assign_safety_support"
                )

                assert (
                    result["workflow_status"]
                    == "awaiting_manual_action"
                )

                assert result["requires_human"] is True

                assert not result.get("errors")

                print(
                    "Human resolution processing: PASSED"
                )

                # TEST 9: Verify task update

                with Session(bind=connection) as db:

                    task = db.get(
                        HumanReviewTask,
                        task_id
                    )

                    assert task.status == "in_review"

                    assert (
                        task.assigned_to
                        == "Test Operator"
                    )

                    visit = db.get(
                        Visit,
                        initial_state["visit_id"]
                    )

                    assert visit.status == "human_review"

                    assert visit.urgency == "urgent"

                print(
                    "PostgreSQL resolution update: PASSED"
                )

                # TEST 10: Verify final graph state

                checkpoint = (
                    recovered_graph.get_state(config)
                )

                assert len(checkpoint.next) == 0

                assert (
                    checkpoint.values["workflow_status"]
                    == "awaiting_manual_action"
                )

                assert (
                    checkpoint.values["requires_human"]
                    is True
                )

                print("Final workflow state: PASSED")

                # Display conversation history

                print("\nCONVERSATION HISTORY")

                print("-" * 60)

                for message in result["conversation"]:

                    speaker = message["speaker"].upper()

                    print(
                        f"{speaker}: "
                        f"{message['message']}"
                    )

        finally:

            # Checkpoint writes use a separate connection
            # pool and must be cleaned up explicitly.

            with checkpoint_context() as checkpointer:

                checkpointer.delete_thread(session_id)

                print(
                    "\nTest checkpoints cleaned up"
                )

    print("\n" + "=" * 60)

    print(
        "ALL 10 PERSISTENT HITL INTEGRATION "
        "CHECKS PASSED"
    )

    print("=" * 60)


if __name__ == "__main__":

    main()