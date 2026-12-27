from datetime import datetime
from typing import Any

from pydantic import (
    BaseModel,
    ConfigDict,
    Field
)

from app.schemas.human_resolution_schema import (
    HumanResolution
)


class EscalationResponse(BaseModel):

    model_config = ConfigDict(
        from_attributes=True
    )

    id: int
    visit_id: int
    thread_id: str
    reason: str
    priority: str
    status: str

    assigned_to: str | None = None
    resolution: str | None = None

    created_at: datetime
    resolved_at: datetime | None = None


class EscalationListResponse(BaseModel):

    total: int
    escalations: list[EscalationResponse]


class AssignEscalationRequest(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    operator_name: str = Field(
        min_length=1,
        max_length=100
    )


class ResolveEscalationRequest(HumanResolution):

    pass


class EscalationActionResponse(BaseModel):

    task_id: int
    status: str
    message: str

    requires_human: bool = True

    result: dict[str, Any] = Field(
        default_factory=dict
    )