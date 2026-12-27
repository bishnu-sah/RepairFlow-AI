from datetime import date, datetime, timedelta
from typing import Literal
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

from app.models import Visit

from app.repositories.visit_repository import (
    VisitRepository
)

from app.schemas.visit_schema import (
    VisitResponse,
    VisitListResponse
)


router = APIRouter(
    prefix="/visits",
    tags=["Visits"]
)


VisitStatus = Literal[
    "booked",
    "confirmed",
    "cancelled",
    "reschedule_requested",
    "scheduled",
    "completed",
    "human_review"
]


# =====================================
# GET ALL VISITS WITH FILTERS
# =====================================

@router.get(
    "",
    response_model=VisitListResponse
)
def get_visits(
    visit_date: date | None = Query(default=None),
    status: VisitStatus | None = Query(default=None),
    db: Session = Depends(get_db)
):

    statement = select(Visit)

    if visit_date is not None:

        statement = statement.where(
            Visit.visit_date == visit_date
        )

    if status is not None:

        statement = statement.where(
            Visit.status == status
        )

    statement = statement.order_by(
        Visit.visit_date,
        Visit.id
    )

    visits = db.scalars(statement).all()

    return VisitListResponse(
        total=len(visits),
        visits=[
            VisitResponse.model_validate(visit)
            for visit in visits
        ]
    )


# =====================================
# GET TOMORROW'S VISITS
# =====================================

@router.get(
    "/tomorrow",
    response_model=VisitListResponse
)
def get_tomorrow_visits(
    db: Session = Depends(get_db)
):

    tomorrow = (
        datetime.now(
            ZoneInfo("Asia/Kolkata")
        ).date()
        + timedelta(days=1)
    )

    visits = VisitRepository.get_by_date(
        db,
        tomorrow
    )

    return VisitListResponse(
        total=len(visits),
        visits=[
            VisitResponse.model_validate(visit)
            for visit in visits
        ]
    )


# =====================================
# GET VISIT BY ID
# =====================================

@router.get(
    "/{visit_id}",
    response_model=VisitResponse
)
def get_visit(
    visit_id: int = Path(gt=0),
    db: Session = Depends(get_db)
):

    visit = VisitRepository.get_by_id(
        db,
        visit_id
    )

    if visit is None:

        raise HTTPException(
            status_code=404,
            detail="Visit not found"
        )

    return VisitResponse.model_validate(
        visit
    )