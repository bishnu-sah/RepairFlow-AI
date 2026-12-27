from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from uuid import uuid4

from app.database.postgresql import SessionLocal

from app.repositories import (
    VisitRepository,
    TechnicianRepository,
    ScheduleRepository,
    WaitingListRepository,
    CallRepository,
    HumanReviewRepository
)


def main():

    tomorrow = (
        datetime.now(
            ZoneInfo("Asia/Kolkata")
        ).date()
        + timedelta(days=1)
    )

    with SessionLocal() as db:

        try:

            visits = (
                VisitRepository.get_tomorrow_booked_visits(db)
            )

            assert visits, "No booked visits found"

            visit, customer = visits[0]

            # Test waiting list repository
            waiting = (
                WaitingListRepository.get_all_waiting(db)
            )

            assert len(waiting) == 4

            print("Waiting customers:", len(waiting))

            eligible = (
                WaitingListRepository.get_eligible_customers(
                    db, "AC", tomorrow
                )
            )

            assert len(eligible) == 2

            print("Eligible AC customers:", len(eligible))

            # Test call repository
            event_id = str(uuid4())

            response = CallRepository.create_response(
                db=db,
                visit_id=visit.id,
                session_id="test-session",
                event_id=event_id,
                call_status="answered",
                dtmf_input="1",
                intent="confirm"
            )

            assert response.id is not None

            print("Call response created:", response.id)

            # Test duplicate event handling
            duplicate = CallRepository.create_response(
                db=db,
                visit_id=visit.id,
                session_id="test-session",
                event_id=event_id,
                call_status="answered"
            )

            assert duplicate.id == response.id

            print("Duplicate event test: PASSED")

            # Test human review repository
            task = HumanReviewRepository.create_task(
                db=db,
                visit_id=visit.id,
                thread_id="test-thread",
                reason="Test human escalation",
                priority="urgent"
            )

            assert task.id is not None

            print("Human review task created:", task.id)

            HumanReviewRepository.assign_task(
                db, task.id, "Test Operator"
            )

            HumanReviewRepository.resolve_task(
                db, task.id, "Test resolved"
            )

            assert task.status == "resolved"

            print("Human review lifecycle: PASSED")

            # Test schedule repository
            slots = TechnicianRepository.get_available_slots(
                db, visit.appliance_type, tomorrow
            )

            assert slots, "No available slots found"

            slot, technician = slots[0]

            locked_slot = ScheduleRepository.lock_slot(
                db, slot.id
            )

            assert locked_slot is not None

            assert ScheduleRepository.get_by_slot(
                db, slot.id
            ) is None

            schedule = ScheduleRepository.create_schedule(
                db=db,
                visit_id=visit.id,
                slot_id=slot.id,
                decision_reason="Repository test"
            )

            assert schedule.id is not None

            print("Schedule created:", schedule.id)

            daily_schedule = (
                ScheduleRepository.get_schedule_by_date(
                    db, tomorrow
                )
            )

            assert any(
                row[0].id == schedule.id
                for row in daily_schedule
            )

            print("Schedule retrieval: PASSED")

            released_slot = ScheduleRepository.remove_schedule(
                db, visit.id
            )

            assert released_slot == slot.id

            print("Schedule removal: PASSED")

            print("-" * 40)
            print("ALL REPOSITORY TESTS PASSED")

        finally:

            db.rollback()

            print("Test changes rolled back")


if __name__ == "__main__":
    main()