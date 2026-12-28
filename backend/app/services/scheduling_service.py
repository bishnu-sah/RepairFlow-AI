from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Visit,
    Technician,
    TechnicianSlot
)

from app.repositories import (
    TechnicianRepository,
    ScheduleRepository
)


class SchedulingService:

    # =====================================
    # LOCK VISIT
    # =====================================

    @staticmethod
    def lock_visit(db: Session, visit_id: int):

        statement = (
            select(Visit)
            .where(Visit.id == visit_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        visit = db.scalar(statement)

        if visit is None:
            raise ValueError("Visit not found")

        return visit

    # =====================================
    # GET AVAILABLE SLOTS
    # =====================================

    @staticmethod
    def get_available_slots(
        db: Session,
        appliance_type: str,
        visit_date: date
    ):

        slots = TechnicianRepository.get_available_slots(
            db,
            appliance_type,
            visit_date
        )

        return [
            {
                "slot_id": slot.id,
                "technician_id": technician.id,
                "technician_name": technician.name,
                "date": slot.slot_date.isoformat(),
                "start_time": slot.start_time.strftime("%H:%M"),
                "end_time": slot.end_time.strftime("%H:%M")
            }
            for slot, technician in slots
        ]

    # =====================================
    # GET EXISTING RESERVATION
    # =====================================

    @staticmethod
    def get_existing_reservation(
        db: Session,
        visit_id: int
    ):

        visit = SchedulingService.lock_visit(
            db,
            visit_id
        )

        schedule = ScheduleRepository.get_by_visit(
            db,
            visit_id
        )

        if schedule is None:

            raise ValueError(
                "No existing reservation found"
            )

        slot = db.get(
            TechnicianSlot,
            schedule.slot_id
        )

        if slot is None:

            raise ValueError(
                "Reserved slot not found"
            )

        return {
            "visit_id": visit.id,
            "appliance_type": visit.appliance_type,
            "slot_id": slot.id,
            "visit_date": slot.slot_date.isoformat(),

            "time_slot": (
                f"{slot.start_time:%H:%M}-"
                f"{slot.end_time:%H:%M}"
            )
        }

    # =====================================
    # CONFIRM APPOINTMENT
    # =====================================

    @staticmethod
    def confirm_visit(
        db: Session,
        visit_id: int
    ):

        visit = SchedulingService.lock_visit(
            db,
            visit_id
        )

        if visit.status not in (
            "booked",
            "confirmed",
            "scheduled"
        ):

            raise ValueError(
                f"Cannot confirm visit with status "
                f"{visit.status}"
            )

        schedule = ScheduleRepository.get_by_visit(
            db,
            visit_id
        )

        if schedule is None:

            raise ValueError(
                "No existing reservation found"
            )

        slot = ScheduleRepository.lock_slot(
            db,
            schedule.slot_id
        )

        if slot is None:

            raise ValueError(
                "Reserved slot not found"
            )

        db.refresh(slot)

        technician = db.get(
            Technician,
            slot.technician_id
        )

        # Validate existing technician reservation

        if (
            technician is None
            or not technician.is_active
            or technician.specialization != visit.appliance_type
            or slot.slot_date != visit.visit_date
        ):

            raise ValueError(
                "Existing reservation is invalid"
            )

        # =====================================
        # NEW: PREFERRED TIME VALIDATION
        # =====================================

        reserved_time = (
            f"{slot.start_time:%H:%M}-"
            f"{slot.end_time:%H:%M}"
        )

        if (
            visit.preferred_slot
            and visit.preferred_slot != reserved_time
        ):

            raise ValueError(
                "Preferred time does not match "
                "the existing reservation"
            )

        # Confirm only after validation succeeds

        visit.status = "scheduled"

        slot.is_available = False

        schedule.decision_reason = (
            "Customer confirmed the existing appointment"
        )

        db.flush()

        return {
            "visit_id": visit.id,
            "status": "scheduled",
            "slot_id": slot.id,
            "reason": schedule.decision_reason
        }

    # =====================================
    # CANCEL APPOINTMENT
    # =====================================

    @staticmethod
    def cancel_visit(
        db: Session,
        visit_id: int
    ):

        visit = SchedulingService.lock_visit(
            db,
            visit_id
        )

        # Idempotent cancellation

        if visit.status == "cancelled":

            return {
                "visit_id": visit.id,
                "status": "cancelled",
                "released_slot_id": None,
                "reason": "Appointment already cancelled"
            }

        if visit.status == "completed":

            raise ValueError(
                "Cannot cancel completed visit"
            )

        schedule = ScheduleRepository.get_by_visit(
            db,
            visit_id
        )

        released_slot_id = None

        if schedule is not None:

            slot = ScheduleRepository.lock_slot(
                db,
                schedule.slot_id
            )

            if slot is None:

                raise ValueError(
                    "Reserved slot not found"
                )

            released_slot_id = slot.id

            ScheduleRepository.remove_schedule(
                db,
                visit_id
            )

            # Release technician slot

            slot.is_available = True

        visit.status = "cancelled"

        db.flush()

        return {
            "visit_id": visit.id,
            "status": "cancelled",
            "released_slot_id": released_slot_id,
            "reason": "Customer requested cancellation"
        }

    # =====================================
    # RESCHEDULE APPOINTMENT
    # =====================================

    @staticmethod
    def reschedule_visit(
        db: Session,
        visit_id: int,
        new_slot_id: int
    ):

        visit = SchedulingService.lock_visit(
            db,
            visit_id
        )

        if visit.status not in (
            "booked",
            "confirmed",
            "scheduled",
            "reschedule_requested"
        ):

            raise ValueError(
                f"Cannot reschedule visit with status "
                f"{visit.status}"
            )

        schedule = ScheduleRepository.get_by_visit(
            db,
            visit_id
        )

        if schedule is None:

            raise ValueError(
                "Existing reservation not found"
            )

        old_slot_id = schedule.slot_id

        # Lock both slots in consistent ID order
        # to reduce database deadlock risk.

        slot_ids = sorted({
            old_slot_id,
            new_slot_id
        })

        statement = (
            select(TechnicianSlot)
            .where(
                TechnicianSlot.id.in_(slot_ids)
            )
            .order_by(TechnicianSlot.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        locked_slots = {
            slot.id: slot
            for slot in db.scalars(statement).all()
        }

        old_slot = locked_slots.get(
            old_slot_id
        )

        new_slot = locked_slots.get(
            new_slot_id
        )

        if old_slot is None or new_slot is None:

            raise ValueError(
                "Invalid technician slot"
            )

        # Validate technician suitability

        technician = db.get(
            Technician,
            new_slot.technician_id
        )

        if (
            technician is None
            or not technician.is_active
            or technician.specialization != visit.appliance_type
        ):

            raise ValueError(
                "Technician is not suitable"
            )

        # Current assignment remains unchanged

        if old_slot_id == new_slot_id:

            return {
                "visit_id": visit.id,
                "status": visit.status,
                "slot_id": old_slot_id,
                "reason": "Customer selected existing slot"
            }

        # Double-booking protection

        existing_assignment = (
            ScheduleRepository.get_by_slot(
                db,
                new_slot_id
            )
        )

        if (
            not new_slot.is_available
            or existing_assignment is not None
        ):

            return {
                "visit_id": visit.id,
                "status": "slot_unavailable",
                "reason": "Requested slot is already occupied",

                "alternatives": (
                    SchedulingService.get_available_slots(
                        db,
                        visit.appliance_type,
                        new_slot.slot_date
                    )
                )
            }

        # Update existing schedule only after
        # all validations have passed.

        schedule.slot_id = new_slot.id

        schedule.decision_reason = (
            "Customer requested a new appointment time"
        )

        # Release the old slot

        old_slot.is_available = True

        # Reserve the new slot

        new_slot.is_available = False

        # Update the visit information

        visit.visit_date = new_slot.slot_date

        visit.preferred_slot = (
            f"{new_slot.start_time:%H:%M}-"
            f"{new_slot.end_time:%H:%M}"
        )

        visit.status = "scheduled"

        db.flush()

        return {
            "visit_id": visit.id,
            "status": "scheduled",
            "old_slot_id": old_slot_id,
            "new_slot_id": new_slot.id,
            "reason": schedule.decision_reason
        }

    # =====================================
    # GET DAILY TECHNICIAN SCHEDULE
    # =====================================

    @staticmethod
    def get_daily_schedule(
        db: Session,
        schedule_date: date
    ):

        rows = ScheduleRepository.get_schedule_by_date(
            db,
            schedule_date
        )

        return [
            {
                "visit_id": visit.id,

                "customer_name": customer.name,

                "appliance_type": visit.appliance_type,

                "technician_name": technician.name,

                "date": slot.slot_date.isoformat(),

                "start_time": slot.start_time.strftime(
                    "%H:%M"
                ),

                "end_time": slot.end_time.strftime(
                    "%H:%M"
                ),

                "status": visit.status,

                "reason": schedule.decision_reason
            }

            for schedule, visit, customer, slot, technician
            in rows

            if visit.status in (
                "confirmed",
                "scheduled"
            )
        ]