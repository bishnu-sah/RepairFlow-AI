from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class TranscriptResponse(BaseModel):

    event_id: str
    session_id: str
    visit_id: int

    speaker: str
    message: str
    language: str

    created_at: datetime


class DecisionLogResponse(BaseModel):

    event_id: str
    session_id: str
    visit_id: int

    decision: str
    reason: str

    result: dict[str, Any] = Field(
        default_factory=dict
    )

    created_at: datetime


class AgentExecutionLogResponse(BaseModel):

    event_id: str
    session_id: str
    visit_id: int

    agent_name: str
    status: str

    duration_ms: int = Field(
        default=0,
        ge=0
    )

    error: str | None = None

    created_at: datetime


class AuditLogResponse(BaseModel):

    total: int = Field(ge=0)

    logs: list[dict[str, Any]] = Field(
        default_factory=list
    )


class SessionAuditResponse(BaseModel):

    session_id: str

    transcripts: list[dict[str, Any]] = Field(
        default_factory=list
    )

    decisions: list[dict[str, Any]] = Field(
        default_factory=list
    )

    executions: list[dict[str, Any]] = Field(
        default_factory=list
    )