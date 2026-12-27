import sys

from pathlib import Path
from datetime import datetime, timedelta, time
from zoneinfo import ZoneInfo

from sqlalchemy import select, func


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


TOMORROW = (
    datetime.now(ZoneInfo("Asia/Kolkata")).date()
    + timedelta(days=1)
)


CUSTOMERS = [
    ("Arjun Sharma", "HSR Layout", "AC"),
    ("Priya Singh", "Koramangala", "Washing Machine"),
    ("Ravi Kumar", "BTM Layout", "Refrigerator"),
    ("Neha Gupta", "Electronic City", "AC"),
    ("Vikram Patel", "Whitefield", "Washing Machine"),
    ("Anjali Verma", "Indiranagar", "Refrigerator"),
    ("Suresh Yadav", "Marathahalli", "AC"),
    ("Pooja Das", "JP Nagar", "Washing Machine"),
    ("Karan Mehta", "Jayanagar", "Refrigerator"),
    ("Sneha Roy", "Bellandur", "AC"),
    ("Aakash Jain", "HSR Layout", "AC"),
    ("Riya Sen", "BTM Layout", "Washing Machine"),
    ("Manish Shah", "Koramangala", "Refrigerator"),
    ("Divya Rao", "JP Nagar", "AC"),
]


TECHNICIANS = [
    ("Rahul", "AC"),
    ("Rohit", "Washing Machine"),
    ("Amit", "Refrigerator"),
]


TIME_SLOTS = [
    (time(9, 0), time(11, 0)),
    (time(11, 0), time(13, 0)),
    (time(14, 0), time(16, 0)),
    (time(16, 0), time(18, 0)),
]


def seed_database():

    with SessionLocal() as db:

        try:

            # Prevent duplicate seed data
            existing_customers = db.scalar(
                select(func.count()).select_from(Customer)
            )

            if existing_customers:
                print("Database already contains customers.")
                print("Skipping seed operation.")
                return

            # Create customers
            customers = []

            for index, (name, address, appliance) in enumerate(
                CUSTOMERS, start=1
            ):

                customer = Customer(
                    name=name,
                    phone=f"MOCK-CUST-{index:03d}",
                    address=f"{address}, Bengaluru",
                    preferred_language=(
                        "hi" if index % 2 == 0 else "en"
                    ),
                    do_not_call=False
                )

                customers.append(customer)

            db.add_all(customers)
            db.flush()

            print("14 customers created")

            # Create technicians
            technicians = []

            for index, (name, specialization) in enumerate(
                TECHNICIANS, start=1
            ):

                technician = Technician(
                    name=name,
                    phone=f"MOCK-TECH-{index:03d}",
                    specialization=specialization,
                    is_active=True
                )

                technicians.append(technician)

            db.add_all(technicians)
            db.flush()

            print("3 technicians created")

            # Create technician availability
            slots = []

            for technician in technicians:

                for start_time, end_time in TIME_SLOTS:

                    slot = TechnicianSlot(
                        technician_id=technician.id,
                        slot_date=TOMORROW,
                        start_time=start_time,
                        end_time=end_time,
                        is_available=True
                    )

                    slots.append(slot)

            db.add_all(slots)

            print("12 technician slots created")

            # Create 10 booked visits
            visits = []

            for index, customer in enumerate(customers[:10]):

                appliance = CUSTOMERS[index][2]

                visit = Visit(
                    customer_id=customer.id,
                    appliance_type=appliance,
                    visit_date=TOMORROW,
                    status="booked",
                    urgency="normal"
                )

                visits.append(visit)

            db.add_all(visits)

            print("10 booked visits created")

            # Create 4 waiting-list customers
            waiting_entries = []

            for index, customer in enumerate(
                customers[10:], start=10
            ):

                waiting_entry = WaitingList(
                    customer_id=customer.id,
                    appliance_type=CUSTOMERS[index][2],
                    preferred_date=TOMORROW,
                    priority=1,
                    status="waiting"
                )

                waiting_entries.append(waiting_entry)

            db.add_all(waiting_entries)

            # Commit everything together
            db.commit()

            print("4 waiting-list entries created")
            print("-" * 40)
            print("Database seeded successfully!")
            print(f"Appointment date: {TOMORROW}")

        except Exception:

            db.rollback()
            raise


if __name__ == "__main__":
    seed_database()