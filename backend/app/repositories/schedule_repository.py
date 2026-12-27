from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.final_schedule import FinalSchedule
from app.models.technician_slot import TechnicianSlot
from app.models.technician import Technician
from app.models.visit import Visit
from app.models.customer import Customer


class ScheduleRepository:

    @staticmethod
    def get_by_visit(db: Session, visit_id: int):

        statement = select(FinalSchedule).where(
            FinalSchedule.visit_id == visit_id
        )

        return db.scalar(statement)

    @staticmethod
    def lock_slot(db: Session, slot_id: int):

        statement = (
            select(TechnicianSlot)
            .where(TechnicianSlot.id == slot_id)
            .with_for_update()
        )

        return db.scalar(statement)

    @staticmethod
    def get_by_slot(db: Session, slot_id: int):

        statement = select(FinalSchedule).where(
            FinalSchedule.slot_id == slot_id
        )

        return db.scalar(statement)

    @staticmethod
    def create_schedule(
        db: Session,
        visit_id: int,
        slot_id: int,
        decision_reason: str
    ):

        schedule = FinalSchedule(
            visit_id=visit_id,
            slot_id=slot_id,
            decision_reason=decision_reason
        )

        db.add(schedule)
        db.flush()

        return schedule

    @staticmethod
    def remove_schedule(
        db: Session,
        visit_id: int
    ):

        schedule = ScheduleRepository.get_by_visit(
            db, visit_id
        )

        if schedule is None:
            return None

        slot_id = schedule.slot_id

        db.delete(schedule)
        db.flush()

        return slot_id

    @staticmethod
    def get_schedule_by_date(
        db: Session,
        schedule_date: date
    ):

        statement = (
            select(
                FinalSchedule,
                Visit,
                Customer,
                TechnicianSlot,
                Technician
            )
            .join(
                Visit,
                FinalSchedule.visit_id == Visit.id
            )
            .join(
                Customer,
                Visit.customer_id == Customer.id
            )
            .join(
                TechnicianSlot,
                FinalSchedule.slot_id == TechnicianSlot.id
            )
            .join(
                Technician,
                TechnicianSlot.technician_id == Technician.id
            )
            .where(
                TechnicianSlot.slot_date == schedule_date
            )
            .order_by(
                Technician.id,
                TechnicianSlot.start_time
            )
        )

        return db.execute(statement).all()