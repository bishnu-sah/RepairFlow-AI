from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.database.postgresql import SessionLocal

from app.services.scheduling_service import SchedulingService

from app.repositories import (
    ScheduleRepository,
    VisitRepository
)


def main():

    tomorrow = (
        datetime.now(ZoneInfo("Asia/Kolkata")).date()
        + timedelta(days=1)
    )

    with SessionLocal() as db:

        try:

            # Test 1: Confirm appointment
            result = SchedulingService.confirm_visit(
                db, visit_id=1
            )

            assert result["status"] == "scheduled"

            original_slot_id = result["slot_id"]

            print("Appointment confirmation: PASSED")

            # Test 2: Check occupied AC slots
            slots = SchedulingService.get_available_slots(
                db, "AC", tomorrow
            )

            assert len(slots) == 0

            print("AC slot availability: PASSED")

            # Test 3: Attempt double booking
            occupied = ScheduleRepository.get_by_visit(
                db, visit_id=4
            )

            result = SchedulingService.reschedule_visit(
                db,
                visit_id=1,
                new_slot_id=occupied.slot_id
            )

            assert result["status"] == "slot_unavailable"

            current = ScheduleRepository.get_by_visit(
                db, visit_id=1
            )

            assert current.slot_id == original_slot_id

            print("Double-booking prevention: PASSED")
            print("Original reservation retained: PASSED")

            # Test 4: Cancel another appointment
            result = SchedulingService.cancel_visit(
                db, visit_id=4
            )

            assert result["status"] == "cancelled"

            released_slot_id = result["released_slot_id"]

            assert released_slot_id is not None

            print("Appointment cancellation: PASSED")

            # Test 5: Verify released slot
            slots = SchedulingService.get_available_slots(
                db, "AC", tomorrow
            )

            assert len(slots) == 1

            assert slots[0]["slot_id"] == released_slot_id

            print("Slot release: PASSED")

            # Test 6: Reschedule appointment
            result = SchedulingService.reschedule_visit(
                db,
                visit_id=1,
                new_slot_id=released_slot_id
            )

            assert result["status"] == "scheduled"

            assert result["new_slot_id"] == released_slot_id

            print("Appointment rescheduling: PASSED")

            # Test 7: Verify old slot is available
            slots = SchedulingService.get_available_slots(
                db, "AC", tomorrow
            )

            assert any(
                slot["slot_id"] == original_slot_id
                for slot in slots
            )

            print("Old slot released: PASSED")

            # Test 8: Repeated cancellation
            result = SchedulingService.cancel_visit(
                db, visit_id=4
            )

            assert result["released_slot_id"] is None

            print("Idempotent cancellation: PASSED")

            # Test 9: Retrieve confirmed schedule
            schedule = SchedulingService.get_daily_schedule(
                db, tomorrow
            )

            assert any(
                row["visit_id"] == 1
                for row in schedule
            )

            assert not any(
                row["visit_id"] == 4
                for row in schedule
            )

            print("Daily schedule retrieval: PASSED")

            # Test 10: Reject cancelled appointment
            try:

                SchedulingService.confirm_visit(
                    db, visit_id=4
                )

            except ValueError:

                print("Invalid status protection: PASSED")

            else:

                raise AssertionError(
                    "Cancelled visit was confirmed"
                )

            print("-" * 45)
            print("ALL SCHEDULING SERVICE TESTS PASSED")

        finally:

            db.rollback()

            print("Test changes rolled back")


if __name__ == "__main__":
    main()