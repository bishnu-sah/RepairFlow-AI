from contextlib import contextmanager
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import select

from app.database.postgresql import SessionLocal

from app.graph.state import create_initial_state
from app.graph.router import route_after_human_review

from app.agents.human_review_agent import human_review_agent

from app.models import (
    Customer,
    Visit,
    HumanReviewTask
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

            with patch(
                "app.agents.human_review_agent.SessionLocal.begin",
                side_effect=test_transaction
            ):

                yield db

        finally:

            if transaction.is_active:

                transaction.rollback()


def build_state(db, visit_id=1):

    visit = db.get(Visit, visit_id)

    assert visit is not None

    customer = db.get(
        Customer,
        visit.customer_id
    )

    session_id = f"human-test-{uuid4()}"

    state = create_initial_state(
        session_id=session_id,
        visit_id=visit.id,
        customer_id=customer.id,
        customer_name=customer.name,
        phone=customer.phone
    )

    state.update({
        "event_id": f"event-{uuid4()}",
        "requires_human": True,
        "escalation_reason": (
            "Customer requires human assistance"
        ),
        "escalation_priority": "normal",
        "next_action": "human_review"
    })

    return state


def main():

    with (
        patch(
            "app.agents.human_review_agent."
            "AuditService.save_escalation"
        ),

        patch(
            "app.agents.human_review_agent."
            "AuditService.save_transcript"
        ),

        patch(
            "app.agents.human_review_agent."
            "AuditService.save_agent_execution"
        )
    ):

        # TEST 1: Normal escalation
        with isolated_database() as db:

            state = build_state(db)

            result = human_review_agent(state)

            assert result["human_task_id"] is not None

            assert result["requires_human"] is True

            assert (
                result["workflow_status"]
                == "awaiting_human"
            )

            task = db.get(
                HumanReviewTask,
                result["human_task_id"]
            )

            assert task is not None

            assert task.status == "pending"

            assert task.priority == "normal"

            assert task.thread_id == state["thread_id"]

            visit = db.get(Visit, 1)

            assert visit.status == "human_review"

            print("Normal escalation: PASSED")

        # TEST 2: Urgent safety escalation
        with isolated_database() as db:

            state = build_state(db, visit_id=2)

            state["urgency"] = "urgent"

            state["escalation_reason"] = (
                "Potential appliance safety hazard"
            )

            result = human_review_agent(state)

            assert (
                result["escalation_priority"]
                == "urgent"
            )

            task = db.get(
                HumanReviewTask,
                result["human_task_id"]
            )

            assert task.priority == "urgent"

            assert "stop using" in (
                result["agent_response"].lower()
            )

            print("Urgent safety escalation: PASSED")

        # TEST 3: Duplicate escalation
        with isolated_database() as db:

            state = build_state(db)

            first_result = human_review_agent(state)

            second_result = human_review_agent(state)

            assert first_result["human_task_id"] is not None

            assert (
                first_result["human_task_id"]
                == second_result["human_task_id"]
            )

            tasks = db.scalars(
                select(HumanReviewTask).where(
                    HumanReviewTask.thread_id
                    == state["thread_id"]
                )
            ).all()

            assert len(tasks) == 1

            print("Duplicate escalation protection: PASSED")

        # TEST 4: Database failure priority
        with isolated_database() as db:

            state = build_state(db)

            state["decision"] = "failed"

            state["escalation_reason"] = (
                "Scheduling operation failed"
            )

            result = human_review_agent(state)

            assert (
                result["escalation_priority"]
                == "high"
            )

            task = db.get(
                HumanReviewTask,
                result["human_task_id"]
            )

            assert task.priority == "high"

            print("Database failure priority: PASSED")

        # TEST 5: Urgent issue with opt-out
        with isolated_database() as db:

            state = build_state(db)

            state["urgency"] = "urgent"

            state["do_not_call"] = True

            state["intent"] = "opt_out"

            result = human_review_agent(state)

            assert result["human_task_id"] is not None

            assert result["do_not_call"] is True

            assert (
                result["escalation_priority"]
                == "urgent"
            )

            db.expire_all()

            customer = db.get(
                Customer,
                state["customer_id"]
            )

            assert customer.do_not_call is True

            print("Urgent escalation with opt-out: PASSED")

        # TEST 6: Invalid priority
        with isolated_database() as db:

            state = build_state(db)

            state["escalation_priority"] = "invalid"

            result = human_review_agent(state)

            assert result["human_task_id"] is not None

            assert (
                result["escalation_priority"]
                == "normal"
            )

            print("Invalid priority handling: PASSED")

        # TEST 7: Invalid customer ownership
        with isolated_database() as db:

            state = build_state(db)

            state["customer_id"] = 999999

            result = human_review_agent(state)

            assert result["human_task_id"] is None

            assert result["workflow_status"] == "failed"

            assert result["next_action"] == "end_call"

            tasks = db.scalars(
                select(HumanReviewTask).where(
                    HumanReviewTask.thread_id
                    == state["thread_id"]
                )
            ).all()

            assert len(tasks) == 0

            print("Customer ownership validation: PASSED")

        # TEST 8: Task creation failure
        with isolated_database() as db:

            state = build_state(db)

            visit = db.get(Visit, 1)

            original_status = visit.status

            def simulate_failure(
                db,
                visit_id,
                thread_id,
                reason,
                priority
            ):

                visit = db.get(Visit, visit_id)

                visit.status = "human_review"

                db.flush()

                raise RuntimeError(
                    "Simulated escalation creation failure"
                )

            with patch(
                "app.agents.human_review_agent."
                "HumanReviewService.create_escalation",
                side_effect=simulate_failure
            ):

                result = human_review_agent(state)

            assert result["human_task_id"] is None

            assert result["workflow_status"] == "failed"

            assert len(result["errors"]) > 0

            db.expire_all()

            visit = db.get(Visit, 1)

            assert visit.status == original_status

            print("Task creation failure rollback: PASSED")

        # TEST 9: Router validation
        assert route_after_human_review({
    "next_action": "await_human_review"
        }) == "human_interrupt"

        assert route_after_human_review({
            "next_action": "end_call"
        }) == "end"

        try:

            route_after_human_review({
                "next_action": "invalid_action"
            })

        except ValueError:

            pass

        else:

            raise AssertionError(
                "Invalid router action was not rejected"
            )

        print("Human Review router validation: PASSED")

    print("-" * 50)

    print("ALL 9 HUMAN REVIEW AGENT TESTS PASSED")

    print("Test database changes rolled back")


if __name__ == "__main__":

    main()