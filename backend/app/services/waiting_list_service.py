from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Visit,
    Customer,
    Technician,
    TechnicianSlot,
    WaitingList
)

from app.repositories import (
    WaitingListRepository,
    ScheduleRepository
)


class WaitingListService:

    @staticmethod
    def format_slot(slot: TechnicianSlot):

        return (
            f"{slot.start_time:%H:%M}-"
            f"{slot.end_time:%H:%M}"
        )

    @staticmethod
    def find_candidates(
        db: Session,
        slot_id: int
    ):

        slot = db.get(TechnicianSlot, slot_id)

        if slot is None:
            raise ValueError("Slot not found")

        if (
            not slot.is_available
            or ScheduleRepository.get_by_slot(
                db, slot_id
            ) is not None
        ):
            return []

        technician = db.get(
            Technician, slot.technician_id
        )

        if technician is None or not technician.is_active:
            return []

        eligible = (
            WaitingListRepository.get_eligible_customers(
                db,
                technician.specialization,
                slot.slot_date
            )
        )

        slot_time = WaitingListService.format_slot(slot)

        candidates = []

        for entry, customer in eligible:

            if (
                entry.preferred_slot
                and entry.preferred_slot != slot_time
            ):
                continue

            candidates.append({
                "waiting_id": entry.id,
                "customer_id": customer.id,
                "customer_name": customer.name,
                "phone": customer.phone,
                "appliance_type": entry.appliance_type,
                "priority": entry.priority,
                "slot_id": slot.id,
                "date": slot.slot_date.isoformat(),
                "time_slot": slot_time,
                "technician_name": technician.name
            })

        return candidates

    @staticmethod
    def get_next_candidate(
        db: Session,
        slot_id: int
    ):

        candidates = WaitingListService.find_candidates(
            db, slot_id
        )

        return candidates[0] if candidates else None

    @staticmethod
    def accept_offer(
        db: Session,
        waiting_id: int,
        slot_id: int
    ):

        # Lock waiting-list entry
        entry = db.scalar(
            select(WaitingList)
            .where(WaitingList.id == waiting_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        if entry is None:
            raise ValueError("Waiting-list entry not found")

        if entry.status not in ("waiting", "offered"):
            raise ValueError(
                f"Invalid waiting-list status: {entry.status}"
            )

        # Lock customer record
        customer = db.scalar(
            select(Customer)
            .where(Customer.id == entry.customer_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        if customer is None:
            raise ValueError("Customer not found")

        if customer.do_not_call:
            raise ValueError("Customer has opted out")

        # Lock requested slot
        slot = ScheduleRepository.lock_slot(
            db, slot_id
        )

        if slot is None:
            raise ValueError("Slot not found")

        db.refresh(slot)

        if (
            not slot.is_available
            or ScheduleRepository.get_by_slot(
                db, slot_id
            ) is not None
        ):
            return {
                "status": "slot_unavailable",
                "reason": "Slot has already been assigned"
            }

        technician = db.get(
            Technician, slot.technician_id
        )

        if (
            technician is None
            or not technician.is_active
            or technician.specialization
            != entry.appliance_type
        ):
            raise ValueError("Technician is not suitable")

        if slot.slot_date != entry.preferred_date:
            raise ValueError("Preferred date does not match")

        slot_time = WaitingListService.format_slot(slot)

        if (
            entry.preferred_slot
            and entry.preferred_slot != slot_time
        ):
            raise ValueError("Preferred time does not match")

        # Prevent duplicate active appointments
        existing_visit = db.scalar(
            select(Visit.id)
            .where(
                Visit.customer_id == customer.id,
                Visit.visit_date == slot.slot_date,
                Visit.appliance_type == entry.appliance_type,
                Visit.status.in_([
                    "booked",
                    "confirmed",
                    "scheduled",
                    "reschedule_requested",
                    "human_review"
                ])
            )
            .limit(1)
        )

        if existing_visit is not None:
            raise ValueError(
                "Customer already has an active appointment"
            )

        # Create new visit
        visit = Visit(
            customer_id=customer.id,
            appliance_type=entry.appliance_type,
            visit_date=slot.slot_date,
            preferred_slot=slot_time,
            status="scheduled",
            urgency="normal"
        )

        db.add(visit)
        db.flush()

        # Create technician assignment
        ScheduleRepository.create_schedule(
            db=db,
            visit_id=visit.id,
            slot_id=slot.id,
            decision_reason=(
                "Waiting-list customer accepted "
                "an available appointment"
            )
        )

        slot.is_available = False
        entry.status = "scheduled"

        db.flush()

        return {
            "status": "scheduled",
            "visit_id": visit.id,
            "waiting_id": entry.id,
            "customer_name": customer.name,
            "technician_name": technician.name,
            "slot_id": slot.id,
            "time_slot": slot_time,
            "reason": "Waiting-list customer accepted the offer"
        }

    @staticmethod
    def decline_offer(
        db: Session,
        waiting_id: int
    ):

        entry = db.scalar(
            select(WaitingList)
            .where(WaitingList.id == waiting_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        if entry is None:
            raise ValueError("Waiting-list entry not found")

        if entry.status not in ("waiting", "offered"):
            raise ValueError("Cannot decline this entry")

        entry.status = "declined"

        db.flush()

        return {
            "waiting_id": entry.id,
            "status": "declined",
            "reason": "Customer declined the appointment"
        }