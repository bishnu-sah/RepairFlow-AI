from datetime import date, datetime

from pydantic import BaseModel, ConfigDict


class VisitResponse(BaseModel):

    model_config = ConfigDict(
        from_attributes=True
    )

    id: int
    customer_id: int
    appliance_type: str
    problem_description: str | None = None
    visit_date: date
    preferred_slot: str | None = None
    status: str
    urgency: str
    created_at: datetime


class VisitListResponse(BaseModel):

    total: int
    visits: list[VisitResponse]