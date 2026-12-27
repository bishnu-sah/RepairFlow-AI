from app.database.postgresql import SessionLocal

from app.services.scheduling_service import (
    SchedulingService
)

from app.services.waiting_list_service import (
    WaitingListService
)

from app.repositories import (
    ScheduleRepository,
    WaitingListRepository,
    VisitRepository
)


def main():

    with SessionLocal() as db:

        try:

            # Test 1: Cancel existing appointment
            result = SchedulingService.cancel_visit(
                db, visit_id=1
            )

            slot_id = result["released_slot_id"]

            assert slot_id is not None

            print("Appointment cancellation: PASSED")

            # Test 2: Find eligible customers
            candidates = WaitingListService.find_candidates(
                db, slot_id
            )

            assert len(candidates) == 2

            print("Eligible customers:", len(candidates))

            for candidate in candidates:

                print(
                    candidate["customer_name"],
                    candidate["appliance_type"]
                )

            # Test 3: Select first customer
            first = WaitingListService.get_next_candidate(
                db, slot_id
            )

            assert first is not None

            print(
                "First candidate:",
                first["customer_name"]
            )

            # Test 4: First customer declines
            result = WaitingListService.decline_offer(
                db, first["waiting_id"]
            )

            assert result["status"] == "declined"

            print("Offer rejection: PASSED")

            # Test 5: Select next customer
            second = WaitingListService.get_next_candidate(
                db, slot_id
            )

            assert second is not None

            assert (
                second["waiting_id"]
                != first["waiting_id"]
            )

            print(
                "Second candidate:",
                second["customer_name"]
            )

            # Test 6: Second customer accepts
            result = WaitingListService.accept_offer(
                db=db,
                waiting_id=second["waiting_id"],
                slot_id=slot_id
            )

            assert result["status"] == "scheduled"

            new_visit_id = result["visit_id"]

            print("Offer acceptance: PASSED")
            print("New visit created:", new_visit_id)

            # Test 7: Verify new appointment
            visit = VisitRepository.get_by_id(
                db, new_visit_id
            )

            assert visit.status == "scheduled"

            schedule = ScheduleRepository.get_by_visit(
                db, new_visit_id
            )

            assert schedule.slot_id == slot_id

            print("New schedule assignment: PASSED")

            # Test 8: Verify waiting-list status
            entry = WaitingListRepository.get_by_id(
                db, second["waiting_id"]
            )

            assert entry.status == "scheduled"

            print("Waiting-list status update: PASSED")

            # Test 9: Prevent occupied-slot allocation
            candidates = WaitingListService.find_candidates(
                db, slot_id
            )

            assert len(candidates) == 0

            print("Occupied slot protection: PASSED")

            # Test 10: Prevent repeated acceptance
            try:

                WaitingListService.accept_offer(
                    db,
                    second["waiting_id"],
                    slot_id
                )

            except ValueError:

                print("Duplicate acceptance protection: PASSED")

            else:

                raise AssertionError(
                    "Duplicate acceptance was allowed"
                )

            print("-" * 45)
            print("ALL WAITING LIST SERVICE TESTS PASSED")

        finally:

            db.rollback()

            print("Test changes rolled back")


if __name__ == "__main__":
    main()