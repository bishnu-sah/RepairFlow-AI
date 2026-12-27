from datetime import datetime

from pydantic import BaseModel, ConfigDict


class CustomerResponse(BaseModel):

    model_config = ConfigDict(
        from_attributes=True
    )

    id: int
    name: str
    phone: str
    address: str
    landmark: str | None = None
    preferred_language: str
    do_not_call: bool
    created_at: datetime


class CustomerListResponse(BaseModel):

    total: int
    customers: list[CustomerResponse]