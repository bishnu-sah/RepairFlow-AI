from contextlib import contextmanager
from unittest.mock import patch

from sqlalchemy import select

from app.database.postgresql import SessionLocal

from app.graph.state import create_initial_state
from app.graph.router import route_after_decision

from app.agents.decision_agent import decision_agent

from app.models import (
    Customer,
    Visit,
    Technician,
    TechnicianSlot,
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

            with patch(
                "app.agents.decision_agent.SessionLocal.begin",
                side_effect=test_transaction
            ):

                yield db

        finally:

            if transaction.is_active:

                transaction.rollback()


def build_state(
    db,
    visit_id=1,
    intent="confirm"
):

    visit = db.get(Visit, visit_id)

    assert visit is not None, (
        f"Visit {visit_id} does not exist"
    )

    customer = db.get(
        Customer,
        visit.customer_id
    )

    state = create_initial_state(
        session_id=f"decision-test-{visit_id}",
        visit_id=visit.id,
        customer_id=customer.id,
        customer_name=customer.name,
        phone=customer.phone
    )

    state.update({
        "event_id": f"decision-event-{visit_id}",
        "intent": intent,
        "appointment_intent": intent,
        "details_complete": True,
        "extracted_details": {
            "appliance_type": visit.appliance_type,
            "problem_description": "Appliance not working",
            "landmark": "Near SBI Bank",
            "preferred_slot": "09:00-11:00",
            "preferred_date": visit.visit_date.isoformat(),
            "urgency": "normal"
        }
    })

    return state


def get_schedule(db, visit_id):

    return db.scalar(
        select(FinalSchedule).where(
            FinalSchedule.visit_id == visit_id
        )
    )


def main():

    with (
        patch(
            "app.agents.decision_agent."
            "AuditService.save_decision"
        ),

        patch(
            "app.agents.decision_agent."
            "AuditService.save_transcript"
        ),

        patch(
            "app.agents.decision_agent."
            "AuditService.save_agent_execution"
        )
    ):

        # TEST 1: Confirm appointment
        with isolated_database() as db:

            state = build_state(
                db,
                intent="confirm"
            )

            result = decision_agent(state)

            assert result["decision"] == "confirm"

            assert (
                result["workflow_status"]
                == "completed"
            )

            db.expire_all()

            visit = db.get(Visit, 1)

            assert visit.status == "scheduled"

            assert route_after_decision(result) == "end"

            print("Appointment confirmation: PASSED")

        # TEST 2: Cancel appointment
        with isolated_database() as db:

            state = build_state(
                db,
                intent="cancel"
            )

            original_schedule = get_schedule(db, 1)

            assert original_schedule is not None

            original_slot_id = original_schedule.slot_id

            result = decision_agent(state)

            assert result["decision"] == "cancel"

            assert (
                result["released_slot_id"]
                == original_slot_id
            )

            db.expire_all()

            visit = db.get(Visit, 1)

            slot = db.get(
                TechnicianSlot,
                original_slot_id
            )

            assert visit.status == "cancelled"

            assert slot.is_available is True

            assert get_schedule(db, 1) is None

            print("Appointment cancellation: PASSED")

            # TEST 3: Waiting-list candidate
            candidate = result["waiting_candidate"]

            assert candidate is not None

            assert (
                candidate["slot_id"]
                == original_slot_id
            )

            assert candidate["appliance_type"] == "AC"

            print("Waiting-list candidate: PASSED")

        # TEST 4: Reschedule request
        with isolated_database() as db:

            state = build_state(
                db,
                visit_id=2,
                intent="reschedule"
            )

            result = decision_agent(state)

            assert result["decision"] == "offer_slots"

            assert (
                result["next_action"]
                == "await_slot_selection"
            )

            assert len(result["available_slots"]) > 0

            assert (
                result["workflow_status"]
                == "awaiting_input"
            )

            print("Reschedule slot options: PASSED")

        # TEST 5: Select available slot
        with isolated_database() as db:

            state = build_state(
                db,
                visit_id=2,
                intent="reschedule"
            )

            original_schedule = get_schedule(db, 2)

            old_slot_id = original_schedule.slot_id

            options = decision_agent(state)

            selected_slot = options[
                "available_slots"
            ][0]

            state["requested_slot_id"] = (
                selected_slot["slot_id"]
            )

            state["event_id"] = "reschedule-selection-001"

            result = decision_agent(state)

            assert result["decision"] == "reschedule"

            db.expire_all()

            updated_schedule = get_schedule(db, 2)

            assert (
                updated_schedule.slot_id
                == selected_slot["slot_id"]
            )

            assert (
                updated_schedule.slot_id
                != old_slot_id
            )

            old_slot = db.get(
                TechnicianSlot,
                old_slot_id
            )

            new_slot = db.get(
                TechnicianSlot,
                selected_slot["slot_id"]
            )

            assert old_slot.is_available is True

            assert new_slot.is_available is False

            print("Successful rescheduling: PASSED")

        # TEST 6: Select occupied slot
        with isolated_database() as db:

            state = build_state(
                db,
                visit_id=2,
                intent="reschedule"
            )

            original_slot_id = get_schedule(
                db, 2
            ).slot_id

            # Visit 5 also belongs to washing machine
            occupied_slot_id = get_schedule(
                db, 5
            ).slot_id

            state["requested_slot_id"] = occupied_slot_id

            result = decision_agent(state)

            assert (
                result["decision"]
                == "offer_alternatives"
            )

            db.expire_all()

            assert (
                get_schedule(db, 2).slot_id
                == original_slot_id
            )

            assert (
                get_schedule(db, 5).slot_id
                == occupied_slot_id
            )

            print("Occupied slot protection: PASSED")

        # TEST 7: Urgent safety issue
        with isolated_database() as db:

            state = build_state(db)

            state["urgency"] = "urgent"

            result = decision_agent(state)

            assert result["decision"] == "escalate"

            assert result["requires_human"] is True

            assert (
                result["escalation_priority"]
                == "urgent"
            )

            assert (
                route_after_decision(result)
                == "human_review"
            )

            print("Urgent safety escalation: PASSED")

        # TEST 8: Customer opt-out
        with isolated_database() as db:

            state = build_state(
                db,
                intent="opt_out"
            )

            state["do_not_call"] = True

            result = decision_agent(state)

            assert result["decision"] == "opt_out"

            db.expire_all()

            customer = db.get(
                Customer,
                state["customer_id"]
            )

            assert customer.do_not_call is True

            print("Customer opt-out persistence: PASSED")

        # TEST 9: Unknown intent
        with isolated_database() as db:

            state = build_state(
                db,
                intent="unknown"
            )

            result = decision_agent(state)

            assert result["decision"] == "escalate"

            assert result["requires_human"] is True

            assert result["next_action"] == "human_review"

            print("Unknown intent escalation: PASSED")

        # TEST 10: Transaction rollback
        with isolated_database() as db:

            state = build_state(db)

            visit = db.get(Visit, 1)

            original_status = visit.status

            original_problem = visit.problem_description

            def simulate_failure(db, visit_id):

                visit = db.get(Visit, visit_id)

                visit.status = "scheduled"

                db.flush()

                raise RuntimeError(
                    "Simulated database operation failure"
                )

            with patch(
                "app.agents.decision_agent."
                "SchedulingService.confirm_visit",
                side_effect=simulate_failure
            ):

                result = decision_agent(state)

            assert result["decision"] == "failed"

            assert result["requires_human"] is True

            db.expire_all()

            visit = db.get(Visit, 1)

            assert visit.status == original_status

            assert (
                visit.problem_description
                == original_problem
            )

            print("Transaction rollback: PASSED")

        # TEST 11: Invalid customer ID
        with isolated_database() as db:

            state = build_state(db)

            state["customer_id"] = 999999

            result = decision_agent(state)

            assert result["decision"] == "failed"

            assert result["requires_human"] is True

            assert result["next_action"] == "human_review"

            print("Customer ownership validation: PASSED")

    print("-" * 50)

    print("ALL 11 DECISION AGENT TESTS PASSED")

    print("Test database changes rolled back")


if __name__ == "__main__":

    main()