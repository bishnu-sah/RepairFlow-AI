from datetime import date, time, timedelta
from uuid import uuid4

from sqlalchemy import select, func

from app.database.postgresql import SessionLocal

from app.models import (
    Customer,
    Visit,
    Technician,
    TechnicianSlot
)

from app.services.scheduling_service import (
    SchedulingService
)

from app.repositories import ScheduleRepository


# =====================================
# CREATE ISOLATED TEST FIXTURES
# =====================================

def create_test_fixtures(db):

    suffix = uuid4().hex[:8]

    # Use a separate future date that does not
    # overlap with existing technician slots.

    latest_slot_date = db.scalar(
        select(func.max(TechnicianSlot.slot_date))
    )

    test_date = date(2099, 1, 1)

    if latest_slot_date is not None:

        test_date = max(
            test_date,
            latest_slot_date + timedelta(days=1)
        )

    # Create temporary mock customers

    customer_one = Customer(
        name="Test Customer One",
        phone=f"TEST-C1-{suffix}",
        address="Test Address One",
        preferred_language="en",
        do_not_call=False
    )

    customer_two = Customer(
        name="Test Customer Two",
        phone=f"TEST-C2-{suffix}",
        address="Test Address Two",
        preferred_language="en",
        do_not_call=False
    )

    db.add_all([
        customer_one,
        customer_two
    ])

    # Create temporary technician

    technician = Technician(
        name="Test AC Technician",
        phone=f"TEST-T-{suffix}",
        specialization="AC",
        is_active=True
    )

    db.add(technician)

    db.flush()

    # Create temporary appointments

    visit_one = Visit(
        customer_id=customer_one.id,
        appliance_type="AC",
        visit_date=test_date,
        status="booked",
        urgency="normal"
    )

    visit_two = Visit(
        customer_id=customer_two.id,
        appliance_type="AC",
        visit_date=test_date,
        status="booked",
        urgency="normal"
    )

    db.add_all([
        visit_one,
        visit_two
    ])

    db.flush()

    # Create two reserved technician slots

    slot_one = TechnicianSlot(
        technician_id=technician.id,
        slot_date=test_date,
        start_time=time(9, 0),
        end_time=time(11, 0),
        is_available=False
    )

    slot_two = TechnicianSlot(
        technician_id=technician.id,
        slot_date=test_date,
        start_time=time(11, 0),
        end_time=time(13, 0),
        is_available=False
    )

    db.add_all([
        slot_one,
        slot_two
    ])

    db.flush()

    # Reserve first slot for first visit

    ScheduleRepository.create_schedule(
        db=db,
        visit_id=visit_one.id,
        slot_id=slot_one.id,
        decision_reason="Test reservation"
    )

    # Reserve second slot for second visit

    ScheduleRepository.create_schedule(
        db=db,
        visit_id=visit_two.id,
        slot_id=slot_two.id,
        decision_reason="Test reservation"
    )

    db.flush()

    return {
        "visit_one": visit_one,
        "visit_two": visit_two,
        "slot_one": slot_one,
        "slot_two": slot_two,
        "test_date": test_date
    }


# =====================================
# RUN SCHEDULING TESTS
# =====================================

def main():

    with SessionLocal() as db:

        try:

            fixtures = create_test_fixtures(db)

            visit_one = fixtures["visit_one"]
            visit_two = fixtures["visit_two"]

            visit_one_id = visit_one.id
            visit_two_id = visit_two.id

            test_date = fixtures["test_date"]

            print("=" * 55)
            print("SCHEDULING SERVICE REGRESSION TESTS")
            print("=" * 55)

            print("Isolated test fixtures: CREATED")

            # =====================================
            # TEST 1: RESERVATION LOOKUP
            # =====================================

            reservation = (
                SchedulingService.get_existing_reservation(
                    db,
                    visit_one_id
                )
            )

            assert reservation["appliance_type"] == "AC"

            assert reservation["time_slot"] == "09:00-11:00"

            assert (
                reservation["visit_date"]
                == test_date.isoformat()
            )

            assert (
                reservation["slot_id"]
                == fixtures["slot_one"].id
            )

            print("Existing reservation lookup: PASSED")

            # =====================================
            # TEST 2: PREFERRED TIME MISMATCH
            # =====================================

            visit_one.preferred_slot = "11:00-13:00"

            db.flush()

            try:

                SchedulingService.confirm_visit(
                    db,
                    visit_one_id
                )

            except ValueError as error:

                assert (
                    "Preferred time does not match"
                    in str(error)
                )

                assert visit_one.status == "booked"

                print("Preferred time mismatch: PASSED")

            else:

                raise AssertionError(
                    "Mismatched appointment was confirmed"
                )

            # Restore valid preference

            visit_one.preferred_slot = "09:00-11:00"

            db.flush()

            # =====================================
            # TEST 3: CONFIRM APPOINTMENT
            # =====================================

            result = SchedulingService.confirm_visit(
                db,
                visit_one_id
            )

            assert result["status"] == "scheduled"

            original_slot_id = result["slot_id"]

            print("Appointment confirmation: PASSED")

            # =====================================
            # TEST 4: OCCUPIED SLOT AVAILABILITY
            # =====================================

            slots = SchedulingService.get_available_slots(
                db,
                "AC",
                test_date
            )

            assert len(slots) == 0

            print("AC slot availability: PASSED")

            # =====================================
            # TEST 5: DOUBLE BOOKING PROTECTION
            # =====================================

            occupied = ScheduleRepository.get_by_visit(
                db,
                visit_two_id
            )

            result = SchedulingService.reschedule_visit(
                db=db,
                visit_id=visit_one_id,
                new_slot_id=occupied.slot_id
            )

            assert result["status"] == "slot_unavailable"

            current = ScheduleRepository.get_by_visit(
                db,
                visit_one_id
            )

            assert current.slot_id == original_slot_id

            print("Double-booking prevention: PASSED")

            print("Original reservation retained: PASSED")

            # =====================================
            # TEST 6: CANCEL APPOINTMENT
            # =====================================

            result = SchedulingService.cancel_visit(
                db,
                visit_two_id
            )

            assert result["status"] == "cancelled"

            released_slot_id = result["released_slot_id"]

            assert released_slot_id is not None

            print("Appointment cancellation: PASSED")

            # =====================================
            # TEST 7: VERIFY RELEASED SLOT
            # =====================================

            slots = SchedulingService.get_available_slots(
                db,
                "AC",
                test_date
            )

            assert len(slots) == 1

            assert slots[0]["slot_id"] == released_slot_id

            print("Slot release: PASSED")

            # =====================================
            # TEST 8: RESCHEDULE APPOINTMENT
            # =====================================

            result = SchedulingService.reschedule_visit(
                db=db,
                visit_id=visit_one_id,
                new_slot_id=released_slot_id
            )

            assert result["status"] == "scheduled"

            assert (
                result["new_slot_id"]
                == released_slot_id
            )

            assert visit_one.preferred_slot == "11:00-13:00"

            print("Appointment rescheduling: PASSED")

            # =====================================
            # TEST 9: VERIFY OLD SLOT RELEASE
            # =====================================

            slots = SchedulingService.get_available_slots(
                db,
                "AC",
                test_date
            )

            assert any(
                slot["slot_id"] == original_slot_id
                for slot in slots
            )

            print("Old slot released: PASSED")

            # =====================================
            # TEST 10: IDEMPOTENT CANCELLATION
            # =====================================

            result = SchedulingService.cancel_visit(
                db,
                visit_two_id
            )

            assert result["released_slot_id"] is None

            print("Idempotent cancellation: PASSED")

            # =====================================
            # TEST 11: DAILY SCHEDULE
            # =====================================

            schedule = SchedulingService.get_daily_schedule(
                db,
                test_date
            )

            assert any(
                row["visit_id"] == visit_one_id
                and row["start_time"] == "11:00"
                and row["end_time"] == "13:00"
                for row in schedule
            )

            assert not any(
                row["visit_id"] == visit_two_id
                for row in schedule
            )

            print("Daily schedule retrieval: PASSED")

            # =====================================
            # TEST 12: INVALID STATUS PROTECTION
            # =====================================

            try:

                SchedulingService.confirm_visit(
                    db,
                    visit_two_id
                )

            except ValueError:

                print("Invalid status protection: PASSED")

            else:

                raise AssertionError(
                    "Cancelled visit was confirmed"
                )

            print("-" * 55)

            print("ALL 12 SCHEDULING TEST CASES PASSED")

            print("-" * 55)

        finally:

            # Remove all temporary test changes
            # without modifying existing demo data.

            db.rollback()

            print("Test changes rolled back")


if __name__ == "__main__":

    main()