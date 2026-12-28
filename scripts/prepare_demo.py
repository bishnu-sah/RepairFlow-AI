import sys

from pathlib import Path
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select, func, text


# Make backend modules importable
BACKEND_DIR = (
    Path(__file__).resolve().parents[1] / "backend"
)

sys.path.insert(0, str(BACKEND_DIR))


from app.database.postgresql import SessionLocal

from app.models import (
    Customer,
    Technician,
    Visit,
    TechnicianSlot,
    WaitingList
)

from app.repositories import ScheduleRepository

from seed_database import (
    CUSTOMERS,
    TECHNICIANS,
    TIME_SLOTS
)


def prepare_demo():

    tomorrow = (
        datetime.now(ZoneInfo("Asia/Kolkata")).date()
        + timedelta(days=1)
    )

    print("=" * 55)
    print("REPAIRFLOW AI - DEMO PREPARATION")
    print("=" * 55)
    print(f"Target date: {tomorrow}")

    with SessionLocal.begin() as db:

        # Prevent concurrent runs of this script
        db.execute(
            text("SELECT pg_advisory_xact_lock(72841001)")
        )

        # Check whether tomorrow already contains data
        existing_visits = db.scalar(
            select(func.count())
            .select_from(Visit)
            .where(Visit.visit_date == tomorrow)
        )

        existing_slots = db.scalar(
            select(func.count())
            .select_from(TechnicianSlot)
            .where(TechnicianSlot.slot_date == tomorrow)
        )

        existing_waiting = db.scalar(
            select(func.count())
            .select_from(WaitingList)
            .where(WaitingList.preferred_date == tomorrow)
        )

        if existing_visits or existing_slots or existing_waiting:

            print("\nTarget date already contains data.")
            print(f"Visits: {existing_visits}")
            print(f"Technician slots: {existing_slots}")
            print(f"Waiting-list entries: {existing_waiting}")
            print("Skipping preparation to preserve existing data.")
            return

        # =====================================
        # 1. REUSE OR CREATE MOCK CUSTOMERS
        # =====================================

        customers = []

        for index, (name, address, appliance) in enumerate(
            CUSTOMERS, start=1
        ):

            phone = f"MOCK-CUST-{index:03d}"

            customer = db.execute(
                select(Customer)
                .where(Customer.phone == phone)
            ).scalar_one_or_none()

            if customer is None:

                customer = Customer(
                    name=name,
                    phone=phone,
                    address=f"{address}, Bengaluru",
                    preferred_language=(
                        "hi" if index % 2 == 0 else "en"
                    ),
                    do_not_call=False
                )

                db.add(customer)
                db.flush()

            customers.append(customer)

        print("\nCustomers prepared:", len(customers))

        # Preserve existing do-not-call preferences
        opted_out = [
            customer.name
            for customer in customers[:10]
            if customer.do_not_call
        ]

        if opted_out:
            print("Warning: opted-out customers:", opted_out)
            print("Their existing call preferences are preserved.")

        # =====================================
        # 2. REUSE OR CREATE TECHNICIANS
        # =====================================

        technicians = []

        for index, (name, specialization) in enumerate(
            TECHNICIANS, start=1
        ):

            phone = f"MOCK-TECH-{index:03d}"

            technician = db.execute(
                select(Technician)
                .where(Technician.phone == phone)
            ).scalar_one_or_none()

            if technician is None:

                technician = Technician(
                    name=name,
                    phone=phone,
                    specialization=specialization,
                    is_active=True
                )

                db.add(technician)
                db.flush()

            if not technician.is_active:

                raise ValueError(
                    f"Technician {name} is inactive"
                )

            if technician.specialization != specialization:

                raise ValueError(
                    f"Technician specialization mismatch: {name}"
                )

            technicians.append(technician)

        print("Technicians prepared:", len(technicians))

        # =====================================
        # 3. CREATE TOMORROW'S SLOTS
        # =====================================

        slots = []

        for technician in technicians:

            for start_time, end_time in TIME_SLOTS:

                slot = TechnicianSlot(
                    technician_id=technician.id,
                    slot_date=tomorrow,
                    start_time=start_time,
                    end_time=end_time,
                    is_available=True
                )

                db.add(slot)

                slots.append((slot, technician))

        db.flush()

        print("Technician slots created:", len(slots))

        # =====================================
        # 4. CREATE TOMORROW'S VISITS
        # =====================================

        visits = []

        for index, customer in enumerate(customers[:10]):

            visit = Visit(
                customer_id=customer.id,
                appliance_type=CUSTOMERS[index][2],
                visit_date=tomorrow,
                status="booked",
                urgency="normal"
            )

            db.add(visit)
            visits.append(visit)

        db.flush()

        print("Booked visits created:", len(visits))

        # =====================================
        # 5. CREATE WAITING-LIST ENTRIES
        # =====================================

        waiting_entries = []

        for index, customer in enumerate(
            customers[10:], start=10
        ):

            waiting_entry = WaitingList(
                customer_id=customer.id,
                appliance_type=CUSTOMERS[index][2],
                preferred_date=tomorrow,
                priority=1,
                status="waiting"
            )

            db.add(waiting_entry)
            waiting_entries.append(waiting_entry)

        db.flush()

        print(
            "Waiting-list entries created:",
            len(waiting_entries)
        )

        # =====================================
        # 6. ASSIGN INITIAL APPOINTMENT SLOTS
        # =====================================

        assigned = 0

        print("\nINITIAL SLOT ALLOCATION")
        print("-" * 55)

        for visit in visits:

            eligible_slots = [

                (slot, technician)

                for slot, technician in slots

                if (
                    technician.specialization
                    == visit.appliance_type
                    and slot.is_available
                )
            ]

            eligible_slots.sort(
                key=lambda item: item[0].start_time
            )

            if not eligible_slots:

                raise ValueError(
                    f"No available slot for visit {visit.id}"
                )

            slot, technician = eligible_slots[0]

            locked_slot = ScheduleRepository.lock_slot(
                db,
                slot.id
            )

            db.refresh(locked_slot)

            if (
                not locked_slot.is_available
                or ScheduleRepository.get_by_slot(
                    db, slot.id
                ) is not None
            ):

                raise ValueError(
                    f"Slot {slot.id} is already occupied"
                )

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

        # Transaction commits when this block exits

    print("\n" + "=" * 55)
    print("DEMO DATA PREPARED SUCCESSFULLY")
    print("=" * 55)

    print(f"Appointment date: {tomorrow}")
    print(f"Customers: {len(customers)}")
    print(f"Technicians: {len(technicians)}")
    print(f"Total slots: {len(slots)}")
    print(f"Booked visits: {len(visits)}")
    print(f"Initial assignments: {assigned}")
    print(f"Available slots: {len(slots) - assigned}")
    print(f"Waiting-list entries: {len(waiting_entries)}")

    print("\nHistorical records preserved.")


if __name__ == "__main__":
    prepare_demo()