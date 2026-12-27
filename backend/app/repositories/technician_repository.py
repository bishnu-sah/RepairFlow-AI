from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.technician import Technician
from app.models.technician_slot import TechnicianSlot
from app.models.final_schedule import FinalSchedule


class TechnicianRepository:

    @staticmethod
    def get_all_active(db: Session):

        statement = select(Technician).where(
            Technician.is_active.is_(True)
        )

        return db.scalars(statement).all()

    @staticmethod
    def get_by_specialization(
        db: Session,
        specialization: str
    ):
        statement = select(Technician).where(
            Technician.specialization == specialization,
            Technician.is_active.is_(True)
        )

        return db.scalars(statement).all()

    @staticmethod
    def get_available_slots(
        db: Session,
        appliance_type: str,
        slot_date: date
    ):
        statement = (
            select(TechnicianSlot, Technician)
            .join(
                Technician,
                TechnicianSlot.technician_id
                == Technician.id
            )
            .outerjoin(
                FinalSchedule,
                FinalSchedule.slot_id
                == TechnicianSlot.id
            )
            .where(
                Technician.specialization == appliance_type,
                Technician.is_active.is_(True),
                TechnicianSlot.slot_date == slot_date,
                TechnicianSlot.is_available.is_(True),
                FinalSchedule.id.is_(None)
            )
            .order_by(
                TechnicianSlot.start_time,
                TechnicianSlot.id
            )
        )

        return db.execute(statement).all()