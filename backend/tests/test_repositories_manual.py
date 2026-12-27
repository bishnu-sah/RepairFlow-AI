from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.database.postgresql import SessionLocal

from app.repositories.customer_repository import (
    CustomerRepository
)

from app.repositories.visit_repository import (
    VisitRepository
)

from app.repositories.technician_repository import (
    TechnicianRepository
)


def main():

    with SessionLocal() as db:

        customers = CustomerRepository.get_all(db)

        print("Total customers:", len(customers))

        visits = (
            VisitRepository.get_tomorrow_booked_visits(db)
        )

        print("Tomorrow's booked visits:", len(visits))

        for visit, customer in visits:

            print(
                visit.id,
                customer.name,
                visit.appliance_type,
                visit.status
            )

        technicians = (
            TechnicianRepository.get_all_active(db)
        )

        print("\nActive technicians:", len(technicians))

        tomorrow = (
            datetime.now(
                ZoneInfo("Asia/Kolkata")
            ).date()
            + timedelta(days=1)
        )

        slots = TechnicianRepository.get_available_slots(
            db,
            "AC",
            tomorrow
        )

        print("\nAvailable AC slots:", len(slots))

        for slot, technician in slots:

            print(
                technician.name,
                slot.start_time,
                slot.end_time
            )


if __name__ == "__main__":
    main()