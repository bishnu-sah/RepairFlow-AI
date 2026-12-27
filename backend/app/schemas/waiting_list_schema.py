from datetime import date, datetime
from typing import Any

from pydantic import (
    BaseModel,
    ConfigDict,
    Field
)


class WaitingListResponse(BaseModel):

    model_config = ConfigDict(
        from_attributes=True
    )

    id: int
    customer_id: int
    appliance_type: str
    preferred_date: date
    preferred_slot: str | None = None
    priority: int
    status: str
    created_at: datetime


class WaitingListItemResponse(
    WaitingListResponse
):

    customer_name: str


class WaitingListCollectionResponse(BaseModel):

    total: int
    customers: list[WaitingListItemResponse]


class WaitingListAcceptRequest(BaseModel):

    model_config = ConfigDict(
        extra="forbid"
    )

    slot_id: int = Field(gt=0)


class WaitingListCandidateResponse(BaseModel):

    waiting_id: int
    customer_id: int
    customer_name: str
    appliance_type: str
    priority: int
    slot_id: int
    date: date
    time_slot: str
    technician_name: str


class WaitingListActionResponse(BaseModel):

    status: str
    message: str
    result: dict[str, Any] = Field(
        default_factory=dict
    )