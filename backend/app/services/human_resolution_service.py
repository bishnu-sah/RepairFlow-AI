import json

from sqlalchemy.orm import Session

from app.schemas.human_resolution_schema import (
    HumanResolution
)

from app.services.human_review_service import (
    HumanReviewService
)

from app.services.scheduling_service import (
    SchedulingService
)

from app.repositories.schedule_repository import (
    ScheduleRepository
)


class HumanResolutionService:

    @staticmethod
    def process_resolution(
        db: Session,
        task_id: int,
        visit_id: int,
        customer_id: int,
        thread_id: str,
        resolution: HumanResolution
    ) -> dict:

        # Lock appointment first
        visit = SchedulingService.lock_visit(
            db,
            visit_id
        )

        if visit.customer_id != customer_id:

            raise ValueError(
                "Customer and visit do not match"
            )

        # Lock human review task
        task = HumanReviewService.lock_task(
            db,
            task_id
        )

        # Validate task ownership
        if task.visit_id != visit_id:

            raise ValueError(
                "Task and visit do not match"
            )

        if task.thread_id != thread_id:

            raise ValueError(
                "Task and thread do not match"
            )

        # Protect against duplicate processing
        if task.status == "resolved":

            return {
                "task_id": task_id,
                "visit_id": visit_id,
                "status": "already_resolved",
                "duplicate": True
            }

        if visit.status != "human_review":

            raise ValueError(
                "Visit is not awaiting human review"
            )

        action = resolution.action

        urgent = (
            task.priority == "urgent"
            or visit.urgency == "urgent"
        )

        # Protect urgent safety cases
        if urgent and action not in (
            "assign_safety_support",
            "cancel_visit"
        ):

            raise ValueError(
                "Urgent safety cases require "
                "safety support or cancellation"
            )

        if (
            action == "contact_customer"
            and visit.customer_id == customer_id
        ):

            from app.repositories.customer_repository import (
                CustomerRepository
            )

            customer = CustomerRepository.get_by_id(
                db,
                customer_id
            )

            if customer and customer.do_not_call:

                raise ValueError(
                    "Customer has opted out of calls"
                )

        # Assign task to operator
        if task.status == "pending":

            HumanReviewService.assign_task(
                db,
                task_id,
                resolution.operator_name
            )

        elif task.status == "in_review":

            if (
                task.assigned_to
                != resolution.operator_name
            ):

                raise ValueError(
                    "Task belongs to another operator"
                )

        else:

            raise ValueError(
                f"Unsupported task status: {task.status}"
            )

        result = {}

        # ACTION 1: Cancel appointment
        if action == "cancel_visit":

            result = SchedulingService.cancel_visit(
                db,
                visit_id
            )

        # ACTION 2: Reschedule appointment
        elif action == "reschedule_visit":

            existing_schedule = (
                ScheduleRepository.get_by_visit(
                    db,
                    visit_id
                )
            )

            if existing_schedule is None:

                raise ValueError(
                    "Visit has no existing reservation"
                )

            # Allow scheduling service to process
            # the reviewed appointment.
            visit.status = "reschedule_requested"

            db.flush()

            result = SchedulingService.reschedule_visit(
                db,
                visit_id,
                resolution.new_slot_id
            )

            if result.get("status") == "slot_unavailable":

                raise ValueError(
                    "Selected slot is unavailable"
                )

        # ACTION 3: Manual customer follow-up
        elif action == "contact_customer":

            result = {
                "status": "follow_up_required",
                "message": (
                    "Manual customer follow-up requested"
                )
            }

        # ACTION 4: Urgent safety support
        elif action == "assign_safety_support":

            result = {
                "status": "safety_handoff_required",
                "priority": "urgent",
                "message": (
                    "Urgent safety handoff recorded"
                )
            }

        # ACTION 5: Resolve customer query
        elif action == "resolve_query":

            result = {
                "status": "query_answer_recorded",
                "answer": resolution.notes
            }

        # Follow-up actions must remain open.
        # Recording a handoff does not mean it happened.
        if action in (
            "contact_customer",
            "assign_safety_support"
        ):

            db.flush()

            return {
                "task_id": task_id,
                "visit_id": visit_id,
                "action": action,
                "operator_name": resolution.operator_name,
                "status": "in_review",
                "result": result,
                "duplicate": False
            }

        # Resolve completed operator actions
        resolution_record = json.dumps(
            {
                "action": action,
                "operator_name": resolution.operator_name,
                "notes": resolution.notes,
                "result": result
            },
            ensure_ascii=False,
            default=str
        )

        HumanReviewService.resolve_task(
            db,
            task_id,
            resolution_record
        )

        db.flush()

        return {
            "task_id": task_id,
            "visit_id": visit_id,
            "action": action,
            "operator_name": resolution.operator_name,
            "status": "resolved",
            "result": result,
            "duplicate": False
        }