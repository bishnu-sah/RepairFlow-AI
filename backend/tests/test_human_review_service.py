from uuid import uuid4

from app.database.postgresql import SessionLocal

from app.services.human_review_service import (
    HumanReviewService
)

from app.repositories import VisitRepository


def main():

    with SessionLocal() as db:

        try:

            thread_id = str(uuid4())

            # Test 1: Create escalation
            result = HumanReviewService.create_escalation(
                db=db,
                visit_id=1,
                thread_id=thread_id,
                reason="Customer reported burning smell",
                priority="urgent"
            )

            task_id = result["task_id"]

            assert result["status"] == "pending"
            assert result["priority"] == "urgent"

            print("Urgent escalation creation: PASSED")

            # Test 2: Verify visit status
            visit = VisitRepository.get_by_id(db, 1)

            assert visit.status == "human_review"
            assert visit.urgency == "urgent"

            print("Visit status update: PASSED")

            # Test 3: Duplicate escalation
            duplicate = HumanReviewService.create_escalation(
                db=db,
                visit_id=1,
                thread_id=thread_id,
                reason="Customer reported burning smell",
                priority="urgent"
            )

            assert duplicate["duplicate"] is True
            assert duplicate["task_id"] == task_id

            print("Duplicate escalation protection: PASSED")

            # Test 4: Retrieve pending tasks
            tasks = HumanReviewService.get_pending_tasks(db)

            assert any(
                task["task_id"] == task_id
                for task in tasks
            )

            print("Pending task retrieval: PASSED")

            # Test 5: Assign human operator
            result = HumanReviewService.assign_task(
                db=db,
                task_id=task_id,
                operator_name="Support Operator"
            )

            assert result["status"] == "in_review"

            print("Human operator assignment: PASSED")

            # Test 6: Resolve task
            result = HumanReviewService.resolve_task(
                db=db,
                task_id=task_id,
                resolution="Escalate to qualified safety technician"
            )

            assert result["status"] == "resolved"
            assert result["ready_to_resume"] is True
            assert result["thread_id"] == thread_id

            print("Human review resolution: PASSED")
            print("LangGraph resume payload: PASSED")

            # Test 7: Prevent repeated resolution
            try:

                HumanReviewService.resolve_task(
                    db,
                    task_id,
                    "Repeated resolution"
                )

            except ValueError:

                print("Invalid status protection: PASSED")

            else:

                raise AssertionError(
                    "Repeated resolution was allowed"
                )

            print("-" * 45)
            print("ALL HUMAN REVIEW SERVICE TESTS PASSED")

        finally:

            db.rollback()

            print("Test changes rolled back")


if __name__ == "__main__":
    main()  