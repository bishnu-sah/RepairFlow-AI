from datetime import datetime, timezone

from sqlalchemy import select, case
from sqlalchemy.orm import Session

from app.models.human_review import HumanReviewTask


class HumanReviewRepository:

    @staticmethod
    def create_task(
        db: Session,
        visit_id: int,
        thread_id: str,
        reason: str,
        priority: str = "normal"
    ):

        task = HumanReviewTask(
            visit_id=visit_id,
            thread_id=thread_id,
            reason=reason,
            priority=priority,
            status="pending"
        )

        db.add(task)
        db.flush()

        return task

    @staticmethod
    def get_by_id(
        db: Session,
        task_id: int
    ):

        return db.get(HumanReviewTask, task_id)

    @staticmethod
    def get_pending_tasks(db: Session):

        priority_order = case(
            (HumanReviewTask.priority == "urgent", 0),
            (HumanReviewTask.priority == "high", 1),
            else_=2
        )

        statement = (
            select(HumanReviewTask)
            .where(
                HumanReviewTask.status == "pending"
            )
            .order_by(
                priority_order,
                HumanReviewTask.created_at
            )
        )

        return db.scalars(statement).all()

    @staticmethod
    def assign_task(
        db: Session,
        task_id: int,
        assigned_to: str
    ):

        task = db.get(HumanReviewTask, task_id)

        if task is None:
            return None

        task.assigned_to = assigned_to
        task.status = "in_review"

        db.flush()

        return task

    @staticmethod
    def resolve_task(
        db: Session,
        task_id: int,
        resolution: str
    ):

        task = db.get(HumanReviewTask, task_id)

        if task is None:
            return None

        task.status = "resolved"
        task.resolution = resolution
        task.resolved_at = datetime.now(timezone.utc)

        db.flush()

        return task