from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import HumanReviewTask

from app.repositories import HumanReviewRepository

from app.services.scheduling_service import SchedulingService


class HumanReviewService:

    VALID_PRIORITIES = {
        "normal",
        "high",
        "urgent"
    }

    @staticmethod
    def create_escalation(
        db: Session,
        visit_id: int,
        thread_id: str,
        reason: str,
        priority: str = "normal"
    ):

        if priority not in HumanReviewService.VALID_PRIORITIES:
            raise ValueError("Invalid priority")

        if not reason.strip():
            raise ValueError("Escalation reason is required")

        visit = SchedulingService.lock_visit(
            db, visit_id
        )

        if visit.status in ("cancelled", "completed"):
            raise ValueError("Visit is no longer active")

        # Prevent duplicate active escalations
        existing = db.scalar(
            select(HumanReviewTask)
            .where(
                HumanReviewTask.visit_id == visit_id,
                HumanReviewTask.thread_id == thread_id,
                HumanReviewTask.status.in_([
                    "pending",
                    "in_review"
                ])
            )
            .limit(1)
        )

        if existing is not None:

            return {
                "task_id": existing.id,
                "visit_id": visit_id,
                "thread_id": thread_id,
                "status": existing.status,
                "priority": existing.priority,
                "duplicate": True
            }

        task = HumanReviewRepository.create_task(
            db=db,
            visit_id=visit_id,
            thread_id=thread_id,
            reason=reason,
            priority=priority
        )

        visit.status = "human_review"

        if priority == "urgent":
            visit.urgency = "urgent"

        db.flush()

        return {
            "task_id": task.id,
            "visit_id": visit.id,
            "thread_id": thread_id,
            "status": task.status,
            "priority": priority,
            "reason": reason,
            "requires_human": True,
            "duplicate": False
        }

    @staticmethod
    def lock_task(db: Session, task_id: int):

        task = db.scalar(
            select(HumanReviewTask)
            .where(HumanReviewTask.id == task_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        if task is None:
            raise ValueError("Review task not found")

        return task

    @staticmethod
    def get_pending_tasks(db: Session):

        tasks = HumanReviewRepository.get_pending_tasks(db)

        return [
            {
                "task_id": task.id,
                "visit_id": task.visit_id,
                "thread_id": task.thread_id,
                "reason": task.reason,
                "priority": task.priority,
                "status": task.status,
                "created_at": task.created_at.isoformat()
            }
            for task in tasks
        ]

    @staticmethod
    def assign_task(
        db: Session,
        task_id: int,
        operator_name: str
    ):

        if not operator_name.strip():
            raise ValueError("Operator name is required")

        task = HumanReviewService.lock_task(
            db, task_id
        )

        if task.status != "pending":
            raise ValueError("Task is not pending")

        task = HumanReviewRepository.assign_task(
            db,
            task_id,
            operator_name
        )

        return {
            "task_id": task.id,
            "status": task.status,
            "assigned_to": task.assigned_to
        }

    @staticmethod
    def resolve_task(
        db: Session,
        task_id: int,
        resolution: str
    ):

        if not resolution.strip():
            raise ValueError("Resolution is required")

        task = HumanReviewService.lock_task(
            db, task_id
        )

        if task.status != "in_review":
            raise ValueError("Task must be in review")

        task = HumanReviewRepository.resolve_task(
            db,
            task_id,
            resolution
        )

        return {
            "task_id": task.id,
            "visit_id": task.visit_id,
            "thread_id": task.thread_id,
            "status": task.status,
            "resolution": task.resolution,
            "ready_to_resume": True
        }