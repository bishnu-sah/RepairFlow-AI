from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Path,
    Query
)

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.postgresql import get_db

from app.models import Technician

from app.services.scheduling_service import (
    SchedulingService
)

from app.schemas.technician_schema import (
    TechnicianResponse,
    TechnicianListResponse
)

from app.schemas.schedule_schema import (
    AvailableSlotResponse,
    AvailableSlotListResponse
)


router = APIRouter(
    prefix="/technicians",
    tags=["Technicians"]
)


# =====================================
# GET ALL TECHNICIANS
# =====================================

@router.get(
    "",
    response_model=TechnicianListResponse
)
def get_technicians(
    specialization: str | None = Query(
        default=None,
        min_length=1,
        max_length=100
    ),
    is_active: bool | None = Query(
        default=None
    ),
    db: Session = Depends(get_db)
):

    statement = select(Technician)

    if specialization is not None:

        statement = statement.where(
            Technician.specialization
            == specialization
        )

    if is_active is not None:

        statement = statement.where(
            Technician.is_active == is_active
        )

    statement = statement.order_by(
        Technician.id
    )

    technicians = db.scalars(
        statement
    ).all()

    return TechnicianListResponse(
        total=len(technicians),
        technicians=[
            TechnicianResponse.model_validate(
                technician
            )
            for technician in technicians
        ]
    )


# =====================================
# GET AVAILABLE TECHNICIAN SLOTS
# =====================================

@router.get(
    "/available-slots",
    response_model=AvailableSlotListResponse
)
def get_available_slots(
    appliance_type: str = Query(
        min_length=1,
        max_length=100
    ),
    slot_date: date | None = Query(
        default=None
    ),
    db: Session = Depends(get_db)
):

    today = datetime.now(
        ZoneInfo("Asia/Kolkata")
    ).date()

    if slot_date is None:

        slot_date = today + timedelta(days=1)

    if slot_date < today:

        raise HTTPException(
            status_code=400,
            detail="Slot date cannot be in the past"
        )

    slots = SchedulingService.get_available_slots(
        db,
        appliance_type,
        slot_date
    )

    return AvailableSlotListResponse(
        total=len(slots),
        slots=[
            AvailableSlotResponse.model_validate(
                slot
            )
            for slot in slots
        ]
    )


# =====================================
# GET TECHNICIAN BY ID
# =====================================

@router.get(
    "/{technician_id}",
    response_model=TechnicianResponse
)
def get_technician(
    technician_id: int = Path(gt=0),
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

    return TechnicianResponse.model_validate(
        technician
    )