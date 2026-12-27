from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.postgresql import get_db
from app.services.dashboard_service import DashboardService
from app.schemas.dashboard_schema import DashboardResponse


router = APIRouter(
    prefix="/dashboard",
    tags=["Dashboard Analytics"],
)


@router.get(
    "",
    response_model=DashboardResponse,
)
def get_dashboard(
    schedule_date: date | None = None,
    db: Session = Depends(get_db),
):

    selected_date = (
        schedule_date
        or DashboardService.get_tomorrow_date()
    )

    result = DashboardService.get_dashboard(
        db=db,
        schedule_date=selected_date,
    )

    return DashboardResponse.model_validate(result)


@router.get(
    "/tomorrow",
    response_model=DashboardResponse,
)
def get_tomorrow_dashboard(
    db: Session = Depends(get_db),
):

    result = DashboardService.get_dashboard(
        db=db,
        schedule_date=DashboardService.get_tomorrow_date(),
    )

    return DashboardResponse.model_validate(result)