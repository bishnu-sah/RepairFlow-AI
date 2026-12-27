from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.waiting_list import WaitingList
from app.models.customer import Customer


class WaitingListRepository:

    @staticmethod
    def get_by_id(
        db: Session,
        waiting_id: int
    ):

        return db.get(WaitingList, waiting_id)

    @staticmethod
    def get_all_waiting(db: Session):

        statement = (
            select(WaitingList, Customer)
            .join(
                Customer,
                WaitingList.customer_id == Customer.id
            )
            .where(
                WaitingList.status == "waiting"
            )
            .order_by(
                WaitingList.priority.desc(),
                WaitingList.created_at,
                WaitingList.id
            )
        )

        return db.execute(statement).all()

    @staticmethod
    def get_eligible_customers(
        db: Session,
        appliance_type: str,
        preferred_date: date
    ):

        statement = (
            select(WaitingList, Customer)
            .join(
                Customer,
                WaitingList.customer_id == Customer.id
            )
            .where(
                WaitingList.appliance_type == appliance_type,
                WaitingList.preferred_date == preferred_date,
                WaitingList.status == "waiting",
                Customer.do_not_call.is_(False)
            )
            .order_by(
                WaitingList.priority.desc(),
                WaitingList.created_at,
                WaitingList.id
            )
        )

        return db.execute(statement).all()

    @staticmethod
    def update_status(
        db: Session,
        waiting_id: int,
        status: str
    ):

        entry = db.get(WaitingList, waiting_id)

        if entry is None:
            return None

        entry.status = status

        db.flush()

        return entry