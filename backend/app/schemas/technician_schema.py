from datetime import datetime

from pydantic import BaseModel, ConfigDict


class TechnicianResponse(BaseModel):

    model_config = ConfigDict(
        from_attributes=True
    )

    id: int
    name: str
    phone: str
    specialization: str
    is_active: bool
    created_at: datetime


class TechnicianListResponse(BaseModel):

    total: int
    technicians: list[TechnicianResponse]