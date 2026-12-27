from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Path
from sqlalchemy.orm import Session

from app.database.postgresql import get_db
from app.models.technician import Technician

from app.repositories.schedule_repository import (
    ScheduleRepository
)

from app.schemas.schedule_schema import (
    ScheduleResponse,
    ScheduleListResponse
)


router = APIRouter(
    prefix="/schedule",
    tags=["Technician Schedule"]
)


# =====================================
# GET TOMORROW'S DATE
# =====================================

def get_tomorrow_date() -> date:

    return (
        datetime.now(
            ZoneInfo("Asia/Kolkata")
        ).date()
        + timedelta(days=1)
    )


# =====================================
# COMMON SCHEDULE RESPONSE BUILDER
# =====================================

def build_schedule_response(
    db: Session,
    selected_date: date,
    technician_id: int | None = None
) -> ScheduleListResponse:

    records = ScheduleRepository.get_schedule_by_date(
        db,
        selected_date
    )

    schedules = []

    for (
        assignment,
        visit,
        customer,
        slot,
        technician
    ) in records:

        # Include only confirmed appointments
        if visit.status not in {
            "confirmed",
            "scheduled"
        }:
            continue

        # Optional technician filter
        if (
            technician_id is not None
            and technician.id != technician_id
        ):
            continue

        schedules.append(
            ScheduleResponse(
                visit_id=visit.id,
                customer_name=customer.name,
                appliance_type=visit.appliance_type,
                technician_name=technician.name,
                visit_date=visit.visit_date,
                start_time=slot.start_time.strftime(
                    "%H:%M"
                ),
                end_time=slot.end_time.strftime(
                    "%H:%M"
                ),
                status=visit.status,
                decision_reason=assignment.decision_reason
            )
        )

    # Sort appointments
    schedules.sort(
        key=lambda item: (
            item.technician_name,
            item.start_time,
            item.visit_id
        )
    )

    return ScheduleListResponse(
        schedule_date=selected_date,
        total=len(schedules),
        schedules=schedules
    )


# =====================================
# GET SCHEDULE BY DATE
# =====================================

@router.get(
    "",
    response_model=ScheduleListResponse
)
def get_schedule(
    schedule_date: date | None = None,
    db: Session = Depends(get_db)
):

    selected_date = (
        schedule_date or get_tomorrow_date()
    )

    return build_schedule_response(
        db=db,
        selected_date=selected_date
    )


# =====================================
# GET TOMORROW'S SCHEDULE
# =====================================

@router.get(
    "/tomorrow",
    response_model=ScheduleListResponse
)
def get_tomorrow_schedule(
    db: Session = Depends(get_db)
):

    return build_schedule_response(
        db=db,
        selected_date=get_tomorrow_date()
    )


# =====================================
# GET TECHNICIAN-SPECIFIC SCHEDULE
# =====================================

@router.get(
    "/technician/{technician_id}",
    response_model=ScheduleListResponse
)
def get_technician_schedule(
    technician_id: int = Path(gt=0),
    schedule_date: date | None = None,
    db: Session = Depends(get_db)
):

    technician = db.get(
        Technician,
        technician_id
    )

    if technician is None:

        raise HTTPException(
            status_code=404,
            detail="Technician not found"
        )

    selected_date = (
        schedule_date or get_tomorrow_date()
    )

    return build_schedule_response(
        db=db,
        selected_date=selected_date,
        technician_id=technician_id
    )