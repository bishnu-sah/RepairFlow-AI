from uuid import uuid4

from pydantic import ValidationError

from app.database.postgresql import SessionLocal

from app.models import (
    Customer,
    Visit,
    HumanReviewTask,
    TechnicianSlot
)

from app.schemas.human_resolution_schema import (
    HumanResolution
)

from app.services.human_review_service import (
    HumanReviewService
)

from app.services.human_resolution_service import (
    HumanResolutionService
)

from app.repositories.schedule_repository import (
    ScheduleRepository
)


def create_review_task(
    db,
    visit_id,
    priority="normal"
):

    visit = db.get(Visit, visit_id)

    assert visit is not None

    thread_id = f"resolution-test-{uuid4()}"

    result = HumanReviewService.create_escalation(
        db=db,
        visit_id=visit_id,
        thread_id=thread_id,
        reason="Human resolution service test",
        priority=priority
    )

    return {
        "task_id": result["task_id"],
        "visit_id": visit_id,
        "customer_id": visit.customer_id,
        "thread_id": thread_id
    }


def create_resolution(
    action,
    operator_name="Test Operator",
    notes="Customer request reviewed by support",
    new_slot_id=None
):

    return HumanResolution(
        action=action,
        operator_name=operator_name,
        notes=notes,
        new_slot_id=new_slot_id
    )


def process(db, context, resolution):

    return HumanResolutionService.process_resolution(
        db=db,
        **context,
        resolution=resolution
    )


def expect_error(
    db,
    callback,
    expected_message
):

    try:

        with db.begin_nested():

            callback()

    except ValueError as exc:

        assert expected_message.lower() in str(exc).lower(), (
            f"Unexpected error: {exc}"
        )

    else:

        raise AssertionError(
            "Expected ValueError was not raised"
        )


def main():

    # =====================================
    # TEST 1: Invalid action validation
    # =====================================

    try:

        HumanResolution(
            action="invalid_action",
            operator_name="Test Operator",
            notes="Invalid action test"
        )

    except ValidationError:

        print("Invalid action validation: PASSED")

    else:

        raise AssertionError(
            "Invalid action was accepted"
        )

    # =====================================
    # TEST 2: Missing reschedule slot
    # =====================================

    try:

        create_resolution(
            action="reschedule_visit"
        )

    except ValidationError:

        print("Missing slot validation: PASSED")

    else:

        raise AssertionError(
            "Reschedule accepted without slot ID"
        )

    with SessionLocal() as db:

        transaction = db.begin()

        try:

            # =====================================
            # TEST 3: Cancellation
            # =====================================

            context = create_review_task(
                db,
                visit_id=1
            )

            schedule = ScheduleRepository.get_by_visit(
                db,
                1
            )

            assert schedule is not None

            slot_id = schedule.slot_id

            resolution = create_resolution(
                action="cancel_visit"
            )

            result = process(
                db,
                context,
                resolution
            )

            assert result["status"] == "resolved"

            visit = db.get(Visit, 1)

            assert visit.status == "cancelled"

            slot = db.get(
                TechnicianSlot,
                slot_id
            )

            assert slot.is_available is True

            assert (
                ScheduleRepository.get_by_visit(db, 1)
                is None
            )

            task = db.get(
                HumanReviewTask,
                context["task_id"]
            )

            assert task.status == "resolved"

            print("Human cancellation: PASSED")

            # =====================================
            # TEST 4: Duplicate resolution
            # =====================================

            result = process(
                db,
                context,
                resolution
            )

            assert result["duplicate"] is True

            assert (
                result["status"]
                == "already_resolved"
            )

            print("Duplicate resolution protection: PASSED")

            # =====================================
            # TEST 5: Urgent safety handoff
            # =====================================

            urgent_context = create_review_task(
                db,
                visit_id=2,
                priority="urgent"
            )

            result = process(
                db,
                urgent_context,
                create_resolution(
                    action="assign_safety_support"
                )
            )

            assert result["status"] == "in_review"

            assert (
                result["result"]["status"]
                == "safety_handoff_required"
            )

            urgent_task = db.get(
                HumanReviewTask,
                urgent_context["task_id"]
            )

            assert urgent_task.status == "in_review"

            print("Urgent safety handoff: PASSED")

            # =====================================
            # TEST 6: Unsafe rescheduling
            # =====================================

            expect_error(
                db,
                lambda: process(
                    db,
                    urgent_context,
                    create_resolution(
                        action="reschedule_visit",
                        new_slot_id=1
                    )
                ),
                "Urgent safety cases"
            )

            print("Urgent rescheduling protection: PASSED")

            # =====================================
            # TEST 7: Operator ownership
            # =====================================

            expect_error(
                db,
                lambda: process(
                    db,
                    urgent_context,
                    create_resolution(
                        action="assign_safety_support",
                        operator_name="Another Operator"
                    )
                ),
                "Task belongs to another operator"
            )

            print("Operator ownership validation: PASSED")

            # =====================================
            # TEST 8: Customer opt-out
            # =====================================

            opt_out_context = create_review_task(
                db,
                visit_id=3
            )

            customer = db.get(
                Customer,
                opt_out_context["customer_id"]
            )

            customer.do_not_call = True

            db.flush()

            expect_error(
                db,
                lambda: process(
                    db,
                    opt_out_context,
                    create_resolution(
                        action="contact_customer"
                    )
                ),
                "Customer has opted out"
            )

            print("Customer opt-out protection: PASSED")

            # =====================================
            # TEST 9: Customer ownership
            # =====================================

            invalid_context = {
                **opt_out_context,
                "customer_id": 999999
            }

            expect_error(
                db,
                lambda: process(
                    db,
                    invalid_context,
                    create_resolution(
                        action="resolve_query"
                    )
                ),
                "Customer and visit do not match"
            )

            print("Customer ownership validation: PASSED")

            # =====================================
            # TEST 10: Thread ownership
            # =====================================

            invalid_context = {
                **opt_out_context,
                "thread_id": "invalid-thread-id"
            }

            expect_error(
                db,
                lambda: process(
                    db,
                    invalid_context,
                    create_resolution(
                        action="resolve_query"
                    )
                ),
                "Task and thread do not match"
            )

            print("Thread ownership validation: PASSED")

            # =====================================
            # TEST 11: Failed operation rollback
            # =====================================

            rollback_context = create_review_task(
                db,
                visit_id=4
            )

            original_schedule = (
                ScheduleRepository.get_by_visit(
                    db,
                    4
                )
            )

            assert original_schedule is not None

            original_slot_id = original_schedule.slot_id

            try:

                with db.begin_nested():

                    process(
                        db,
                        rollback_context,
                        create_resolution(
                            action="cancel_visit"
                        )
                    )

                    # Simulate failure before commit
                    raise RuntimeError(
                        "Simulated transaction failure"
                    )

            except RuntimeError as exc:

                assert str(exc) == (
                    "Simulated transaction failure"
                )

            db.expire_all()

            visit = db.get(Visit, 4)

            assert visit.status == "human_review"

            task = db.get(
                HumanReviewTask,
                rollback_context["task_id"]
            )

            assert task.status == "pending"

            restored_schedule = (
                ScheduleRepository.get_by_visit(
                    db,
                    4
                )
            )

            assert restored_schedule is not None

            assert (
                restored_schedule.slot_id
                == original_slot_id
            )

            print("Transaction rollback: PASSED")

            # =====================================
            # TEST 12: Resolve customer query
            # =====================================

            query_context = create_review_task(
                db,
                visit_id=5
            )

            result = process(
                db,
                query_context,
                create_resolution(
                    action="resolve_query",
                    notes=(
                        "Final repair cost depends "
                        "on technician inspection"
                    )
                )
            )

            assert result["status"] == "resolved"

            assert (
                result["result"]["status"]
                == "query_answer_recorded"
            )

            task = db.get(
                HumanReviewTask,
                query_context["task_id"]
            )

            assert task.status == "resolved"

            assert task.resolution is not None

            print("Customer query resolution: PASSED")

        finally:

            if transaction.is_active:

                transaction.rollback()

    print("-" * 60)

    print("ALL 12 HUMAN RESOLUTION SERVICE TESTS PASSED")

    print("Test database changes rolled back")


if __name__ == "__main__":

    main()