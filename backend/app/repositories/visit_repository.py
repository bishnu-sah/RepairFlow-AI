from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.visit import Visit
from app.models.customer import Customer


class VisitRepository:

    @staticmethod
    def get_by_id(
        db: Session,
        visit_id: int
    ):
        return db.get(Visit, visit_id)

    @staticmethod
    def get_tomorrow_booked_visits(
        db: Session
    ):
        tomorrow = (
            datetime.now(
                ZoneInfo("Asia/Kolkata")
            ).date()
            + timedelta(days=1)
        )

        statement = (
            select(Visit, Customer)
            .join(
                Customer,
                Visit.customer_id == Customer.id
            )
            .where(
                Visit.visit_date == tomorrow,
                Visit.status == "booked",
                Customer.do_not_call.is_(False)
            )
            .order_by(Visit.id)
        )

        return db.execute(statement).all()

    @staticmethod
    def get_by_date(
        db: Session,
        visit_date: date
    ):
        statement = select(Visit).where(
            Visit.visit_date == visit_date
        )

        return db.scalars(statement).all()

    @staticmethod
    def update_status(
        db: Session,
        visit_id: int,
        status: str
    ):
        visit = db.get(Visit, visit_id)

        if visit is None:
            return None

        visit.status = status

        db.flush()

        return visit

    @staticmethod
    def update_details(
        db: Session,
        visit_id: int,
        problem_description: str,
        preferred_slot: str,
        urgency: str = "normal"
    ):
        visit = db.get(Visit, visit_id)

        if visit is None:
            return None

        visit.problem_description = problem_description
        visit.preferred_slot = preferred_slot
        visit.urgency = urgency

        db.flush()

        return visit