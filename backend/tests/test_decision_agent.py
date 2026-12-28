from contextlib import contextmanager
from unittest.mock import patch
from datetime import time, timedelta
from uuid import uuid4

from sqlalchemy import select

from app.database.postgresql import SessionLocal

from app.graph.state import create_initial_state
from app.graph.router import route_after_decision

from app.agents.decision_agent import decision_agent

from app.models import (
    Customer,
    Visit,
    TechnicianSlot,
    FinalSchedule,
    WaitingList
)

# Reuse the isolated scheduling fixtures
# that already passed all 12 tests.

from tests.test_scheduling_service import (
    create_test_fixtures
)


# =========================================
# ISOLATED DATABASE TRANSACTION
# =========================================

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


# =========================================
# CREATE DECISION AGENT FIXTURES
# =========================================

def create_decision_fixtures(db):

    fixtures = create_test_fixtures(db)

    test_date = fixtures["test_date"]

    technician_id = (
        fixtures["slot_one"].technician_id
    )

    # Existing test fixture contains two
    # occupied AC slots: 09-11 and 11-13.
    #
    # Add two available slots.

    available_one = TechnicianSlot(
        technician_id=technician_id,
        slot_date=test_date,
        start_time=time(14, 0),
        end_time=time(16, 0),
        is_available=True
    )

    available_two = TechnicianSlot(
        technician_id=technician_id,
        slot_date=test_date,
        start_time=time(16, 0),
        end_time=time(18, 0),
        is_available=True
    )

    # Add a slot on the following date
    # for changed-date tests.

    next_date = test_date + timedelta(days=1)

    next_day_slot = TechnicianSlot(
        technician_id=technician_id,
        slot_date=next_date,
        start_time=time(9, 0),
        end_time=time(11, 0),
        is_available=True
    )

    db.add_all([
        available_one,
        available_two,
        next_day_slot
    ])

    # Create an eligible waiting-list customer.

    suffix = uuid4().hex[:8]

    waiting_customer = Customer(
        name="Test Waiting Customer",
        phone=f"TEST-W-{suffix}",
        address="Test Waiting Address",
        preferred_language="en",
        do_not_call=False
    )

    db.add(waiting_customer)

    db.flush()

    waiting_entry = WaitingList(
        customer_id=waiting_customer.id,
        appliance_type="AC",
        preferred_date=test_date,
        priority=1,
        status="waiting"
    )

    db.add(waiting_entry)

    db.flush()

    fixtures.update({
        "available_one": available_one,
        "available_two": available_two,
        "next_day_slot": next_day_slot,
        "next_date": next_date,
        "waiting_customer": waiting_customer,
        "waiting_entry": waiting_entry
    })

    return fixtures


# =========================================
# GET EXISTING SCHEDULE
# =========================================

def get_schedule(db, visit_id):

    return db.scalar(
        select(FinalSchedule)
        .where(
            FinalSchedule.visit_id == visit_id
        )
    )


# =========================================
# BUILD AGENT STATE
# =========================================

def build_state(
    db,
    visit_id,
    intent="confirm"
):

    visit = db.get(
        Visit,
        visit_id
    )

    assert visit is not None

    customer = db.get(
        Customer,
        visit.customer_id
    )

    schedule = get_schedule(
        db,
        visit_id
    )

    assert schedule is not None

    slot = db.get(
        TechnicianSlot,
        schedule.slot_id
    )

    preferred_slot = (
        f"{slot.start_time:%H:%M}-"
        f"{slot.end_time:%H:%M}"
    )

    state = create_initial_state(
        session_id=f"decision-test-{uuid4()}",
        visit_id=visit.id,
        customer_id=customer.id,
        customer_name=customer.name,
        phone=customer.phone
    )

    state.update({
        "event_id": str(uuid4()),

        "intent": intent,

        "appointment_intent": intent,

        "details_complete": True,

        "extracted_details": {
            "appliance_type": visit.appliance_type,
            "problem_description": "Appliance not working",
            "landmark": "Near SBI Bank",
            "preferred_slot": preferred_slot,
            "preferred_date": visit.visit_date.isoformat(),
            "urgency": "normal"
        }
    })

    return state


# =========================================
# MAIN TEST SUITE
# =========================================

def main():

    print("=" * 60)
    print("DECISION AGENT REGRESSION TESTS")
    print("=" * 60)

    # Prevent test data from entering MongoDB.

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

        # =====================================
        # TEST 1: CONFIRM APPOINTMENT
        # =====================================

        with isolated_database() as db:

            f = create_decision_fixtures(db)

            visit_id = f["visit_one"].id

            state = build_state(
                db,
                visit_id
            )

            result = decision_agent(state)

            assert result["decision"] == "confirm"

            assert (
                result["workflow_status"]
                == "completed"
            )

            db.expire_all()

            visit = db.get(Visit, visit_id)

            assert visit.status == "scheduled"

            assert (
                route_after_decision(result)
                == "end"
            )

            print("1. Appointment confirmation: PASSED")

        # =====================================
        # TEST 2: CANCEL APPOINTMENT
        # =====================================

        with isolated_database() as db:

            f = create_decision_fixtures(db)

            visit_id = f["visit_one"].id

            state = build_state(
                db,
                visit_id,
                intent="cancel"
            )

            original_slot_id = get_schedule(
                db,
                visit_id
            ).slot_id

            result = decision_agent(state)

            assert result["decision"] == "cancel"

            assert (
                result["released_slot_id"]
                == original_slot_id
            )

            db.expire_all()

            visit = db.get(Visit, visit_id)

            slot = db.get(
                TechnicianSlot,
                original_slot_id
            )

            assert visit.status == "cancelled"

            assert slot.is_available is True

            assert get_schedule(db, visit_id) is None

            print("2. Appointment cancellation: PASSED")

            # =================================
            # TEST 3: WAITING-LIST CANDIDATE
            # =================================

            candidate = result["waiting_candidate"]

            assert candidate is not None

            assert (
                candidate["slot_id"]
                == original_slot_id
            )

            assert (
                candidate["appliance_type"]
                == "AC"
            )

            print("3. Waiting-list candidate: PASSED")

        # =====================================
        # TEST 4: RESCHEDULE OPTIONS
        # =====================================

        with isolated_database() as db:

            f = create_decision_fixtures(db)

            state = build_state(
                db,
                f["visit_one"].id,
                intent="reschedule"
            )

            result = decision_agent(state)

            assert result["decision"] == "offer_slots"

            assert (
                result["next_action"]
                == "await_slot_selection"
            )

            assert len(result["available_slots"]) == 2

            assert (
                result["workflow_status"]
                == "awaiting_input"
            )

            assert result["intent"] == "reschedule"

            print("4. Reschedule slot options: PASSED")

        # =====================================
        # TEST 5: SUCCESSFUL RESCHEDULING
        # =====================================

        with isolated_database() as db:

            f = create_decision_fixtures(db)

            visit_id = f["visit_one"].id

            state = build_state(
                db,
                visit_id,
                intent="reschedule"
            )

            options = decision_agent(state)

            assert (
                options["next_action"]
                == "await_slot_selection"
            )

            selected_slot = options[
                "available_slots"
            ][0]

            original_slot_id = get_schedule(
                db,
                visit_id
            ).slot_id

            # Simulate the next LangGraph turn.

            state.update(options)

            state["requested_slot_id"] = (
                selected_slot["slot_id"]
            )

            state["event_id"] = str(uuid4())

            result = decision_agent(state)

            assert result["decision"] == "reschedule"

            assert (
                result["workflow_status"]
                == "completed"
            )

            db.expire_all()

            updated_schedule = get_schedule(
                db,
                visit_id
            )

            assert (
                updated_schedule.slot_id
                == selected_slot["slot_id"]
            )

            old_slot = db.get(
                TechnicianSlot,
                original_slot_id
            )

            new_slot = db.get(
                TechnicianSlot,
                selected_slot["slot_id"]
            )

            visit = db.get(
                Visit,
                visit_id
            )

            assert old_slot.is_available is True

            assert new_slot.is_available is False

            assert visit.status == "scheduled"

            assert (
                visit.problem_description
                == "Appliance not working"
            )

            assert visit.preferred_slot == (
                f"{new_slot.start_time:%H:%M}-"
                f"{new_slot.end_time:%H:%M}"
            )

            print("5. Successful rescheduling: PASSED")

        # =====================================
        # TEST 6: OCCUPIED SLOT PROTECTION
        # =====================================

        with isolated_database() as db:

            f = create_decision_fixtures(db)

            visit_id = f["visit_one"].id

            state = build_state(
                db,
                visit_id,
                intent="reschedule"
            )

            original_slot_id = f["slot_one"].id

            occupied_slot_id = f["slot_two"].id

            state["requested_slot_id"] = (
                occupied_slot_id
            )

            result = decision_agent(state)

            assert (
                result["decision"]
                == "offer_alternatives"
            )

            assert (
                result["next_action"]
                == "await_slot_selection"
            )

            db.expire_all()

            assert (
                get_schedule(db, visit_id).slot_id
                == original_slot_id
            )

            assert (
                get_schedule(
                    db,
                    f["visit_two"].id
                ).slot_id
                == occupied_slot_id
            )

            print("6. Occupied slot protection: PASSED")

        # =====================================
        # TEST 7: URGENT SAFETY ISSUE
        # =====================================

        with isolated_database() as db:

            f = create_decision_fixtures(db)

            state = build_state(
                db,
                f["visit_one"].id
            )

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

            print("7. Urgent safety escalation: PASSED")

        # =====================================
        # TEST 8: CUSTOMER OPT-OUT
        # =====================================

        with isolated_database() as db:

            f = create_decision_fixtures(db)

            state = build_state(
                db,
                f["visit_one"].id,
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

            print("8. Customer opt-out persistence: PASSED")

        # =====================================
        # TEST 9: UNKNOWN INTENT
        # =====================================

        with isolated_database() as db:

            f = create_decision_fixtures(db)

            state = build_state(
                db,
                f["visit_one"].id,
                intent="unknown"
            )

            result = decision_agent(state)

            assert result["decision"] == "escalate"

            assert result["requires_human"] is True

            assert (
                result["next_action"]
                == "human_review"
            )

            print("9. Unknown intent escalation: PASSED")

        # =====================================
        # TEST 10: TRANSACTION ROLLBACK
        # =====================================

        with isolated_database() as db:

            f = create_decision_fixtures(db)

            visit_id = f["visit_one"].id

            state = build_state(
                db,
                visit_id
            )

            visit = db.get(Visit, visit_id)

            original_status = visit.status

            original_problem = visit.problem_description

            original_preference = visit.preferred_slot

            def simulate_failure(db, visit_id):

                visit = db.get(
                    Visit,
                    visit_id
                )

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

            visit = db.get(Visit, visit_id)

            assert visit.status == original_status

            assert (
                visit.problem_description
                == original_problem
            )

            assert (
                visit.preferred_slot
                == original_preference
            )

            print("10. Transaction rollback: PASSED")

        # =====================================
        # TEST 11: CUSTOMER OWNERSHIP
        # =====================================

        with isolated_database() as db:

            f = create_decision_fixtures(db)

            state = build_state(
                db,
                f["visit_one"].id
            )

            # Use another valid customer ID.

            state["customer_id"] = (
                f["visit_two"].customer_id
            )

            result = decision_agent(state)

            assert result["decision"] == "failed"

            assert result["requires_human"] is True

            assert (
                result["next_action"]
                == "human_review"
            )

            print("11. Customer ownership validation: PASSED")

        # =====================================
        # TEST 12: APPLIANCE CONFLICT
        # =====================================

        with isolated_database() as db:

            f = create_decision_fixtures(db)

            visit_id = f["visit_one"].id

            state = build_state(
                db,
                visit_id
            )

            state["extracted_details"][
                "appliance_type"
            ] = "Refrigerator"

            result = decision_agent(state)

            assert result["decision"] == "escalate"

            assert result["requires_human"] is True

            assert (
                result["next_action"]
                == "human_review"
            )

            assert "appliance" in (
                result["escalation_reason"].lower()
            )

            db.expire_all()

            visit = db.get(Visit, visit_id)

            assert visit.appliance_type == "AC"

            assert visit.status == "booked"

            assert (
                get_schedule(db, visit_id).slot_id
                == f["slot_one"].id
            )

            print("12. Appliance conflict escalation: PASSED")

        # =====================================
        # TEST 13: CHANGED PREFERRED TIME
        # =====================================

        with isolated_database() as db:

            f = create_decision_fixtures(db)

            visit_id = f["visit_one"].id

            state = build_state(
                db,
                visit_id,
                intent="confirm"
            )

            state["extracted_details"][
                "preferred_slot"
            ] = "16:00-18:00"

            result = decision_agent(state)

            assert result["intent"] == "reschedule"

            assert (
                result["appointment_intent"]
                == "reschedule"
            )

            assert (
                result["next_action"]
                == "await_slot_selection"
            )

            # Preferred slot must be offered first.

            assert (
                result["available_slots"][0]["slot_id"]
                == f["available_two"].id
            )

            assert (
                get_schedule(db, visit_id).slot_id
                == f["slot_one"].id
            )

            assert (
                db.get(Visit, visit_id).status
                == "booked"
            )

            print(
                "13. Changed time and slot prioritization: "
                "PASSED"
            )

        # =====================================
        # TEST 14: CHANGED PREFERRED DATE
        # =====================================

        with isolated_database() as db:

            f = create_decision_fixtures(db)

            state = build_state(
                db,
                f["visit_one"].id
            )

            state["extracted_details"][
                "preferred_date"
            ] = f["next_date"].isoformat()

            result = decision_agent(state)

            assert result["intent"] == "reschedule"

            assert (
                result["next_action"]
                == "await_slot_selection"
            )

            assert len(result["available_slots"]) == 1

            assert (
                result["available_slots"][0]["slot_id"]
                == f["next_day_slot"].id
            )

            assert (
                get_schedule(
                    db,
                    f["visit_one"].id
                ).slot_id
                == f["slot_one"].id
            )

            print("14. Changed appointment date: PASSED")

        # =====================================
        # TEST 15: NO AVAILABLE SLOTS
        # =====================================

        with isolated_database() as db:

            f = create_decision_fixtures(db)

            visit_id = f["visit_one"].id

            state = build_state(
                db,
                visit_id
            )

            unavailable_date = (
                f["next_date"]
                + timedelta(days=1)
            )

            state["extracted_details"][
                "preferred_date"
            ] = unavailable_date.isoformat()

            result = decision_agent(state)

            assert result["requires_human"] is True

            assert (
                result["next_action"]
                == "human_review"
            )

            assert result["available_slots"] == []

            assert (
                get_schedule(db, visit_id).slot_id
                == f["slot_one"].id
            )

            print("15. No available slots escalation: PASSED")

        # =====================================
        # TEST 16: APPLIANCE NORMALIZATION
        # =====================================

        with isolated_database() as db:

            f = create_decision_fixtures(db)

            state = build_state(
                db,
                f["visit_one"].id
            )

            state["extracted_details"][
                "appliance_type"
            ] = "air conditioner"

            result = decision_agent(state)

            assert result["decision"] == "confirm"

            assert result["requires_human"] is False

            print("16. Appliance normalization: PASSED")

    print("-" * 60)

    print("ALL 16 DECISION AGENT TESTS PASSED")

    print("Test database changes rolled back")

    print("-" * 60)


if __name__ == "__main__":

    main()