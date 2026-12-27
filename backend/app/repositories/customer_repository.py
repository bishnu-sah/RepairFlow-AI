from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.customer import Customer


class CustomerRepository:

    @staticmethod
    def get_by_id(
        db: Session,
        customer_id: int
    ):
        return db.get(Customer, customer_id)

    @staticmethod
    def get_by_phone(
        db: Session,
        phone: str
    ):
        statement = select(Customer).where(
            Customer.phone == phone
        )

        return db.scalar(statement)

    @staticmethod
    def get_all(db: Session):

        statement = select(Customer).order_by(
            Customer.id
        )

        return db.scalars(statement).all()

    @staticmethod
    def set_do_not_call(
        db: Session,
        customer_id: int
    ):
        customer = db.get(Customer, customer_id)

        if customer is None:
            return None

        customer.do_not_call = True

        db.flush()

        return customer