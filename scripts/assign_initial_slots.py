import sys

from pathlib import Path
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select


BACKEND_DIR = (
    Path(__file__).resolve().parents[1] / "backend"
)

sys.path.insert(0, str(BACKEND_DIR))


from app.database.postgresql import SessionLocal
from app.models import Visit

from app.repositories import (
    TechnicianRepository,
    ScheduleRepository
)


def assign_initial_slots():

    tomorrow = (
        datetime.now(ZoneInfo("Asia/Kolkata")).date()
        + timedelta(days=1)
    )

    with SessionLocal.begin() as db:

        statement = (
            select(Visit)
            .where(
                Visit.visit_date == tomorrow,
                Visit.status == "booked"
            )
            .order_by(Visit.id)
            .with_for_update()
        )

        visits = db.scalars(statement).all()

        if not visits:
            raise ValueError("No booked visits found")

        assigned = 0

        for visit in visits:

            existing = ScheduleRepository.get_by_visit(
                db, visit.id
            )

            if existing is not None:
                continue

            slots = TechnicianRepository.get_available_slots(
                db,
                visit.appliance_type,
                tomorrow
            )

            if not slots:
                raise ValueError(
                    f"No available slot for visit {visit.id}"
                )

            slot, technician = slots[0]

            locked_slot = ScheduleRepository.lock_slot(
                db, slot.id
            )

            db.refresh(locked_slot)

            if (
                not locked_slot.is_available
                or ScheduleRepository.get_by_slot(
                    db, slot.id
                ) is not None
            ):
                raise ValueError("Slot already occupied")

            ScheduleRepository.create_schedule(
                db=db,
                visit_id=visit.id,
                slot_id=slot.id,
                decision_reason="Initial mock appointment"
            )

            locked_slot.is_available = False

            db.flush()

            assigned += 1

            print(
                f"Visit {visit.id} | "
                f"{technician.name} | "
                f"{slot.start_time} - {slot.end_time}"
            )

    print("-" * 45)
    print(f"New assignments: {assigned}")
    print("Initial appointment allocation completed")


if __name__ == "__main__":
    assign_initial_slots()