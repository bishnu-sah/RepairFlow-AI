from typing import Annotated

from fastapi import APIRouter, Query, Path

from app.services.audit_query_service import (
    AuditQueryService,
)

from app.schemas.log_schema import (
    AuditLogResponse,
    SessionAuditResponse,
)


router = APIRouter(
    prefix="/logs",
    tags=["Agent Audit Logs"],
)


SessionFilter = Annotated[
    str | None,
    Query(min_length=1, max_length=100),
]

VisitFilter = Annotated[
    int | None,
    Query(gt=0),
]

SkipFilter = Annotated[
    int,
    Query(ge=0),
]

LimitFilter = Annotated[
    int,
    Query(ge=1, le=200),
]


@router.get(
    "/transcripts",
    response_model=AuditLogResponse,
)
def get_transcripts(
    session_id: SessionFilter = None,
    visit_id: VisitFilter = None,
    skip: SkipFilter = 0,
    limit: LimitFilter = 50,
):

    return AuditQueryService.get_logs(
        collection_name="call_transcripts",
        session_id=session_id,
        visit_id=visit_id,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/extracted-details",
    response_model=AuditLogResponse,
)
def get_extracted_details(
    session_id: SessionFilter = None,
    visit_id: VisitFilter = None,
    skip: SkipFilter = 0,
    limit: LimitFilter = 50,
):

    return AuditQueryService.get_logs(
        collection_name="extracted_details",
        session_id=session_id,
        visit_id=visit_id,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/decisions",
    response_model=AuditLogResponse,
)
def get_decisions(
    session_id: SessionFilter = None,
    visit_id: VisitFilter = None,
    skip: SkipFilter = 0,
    limit: LimitFilter = 50,
):

    return AuditQueryService.get_logs(
        collection_name="decision_logs",
        session_id=session_id,
        visit_id=visit_id,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/executions",
    response_model=AuditLogResponse,
)
def get_executions(
    session_id: SessionFilter = None,
    visit_id: VisitFilter = None,
    skip: SkipFilter = 0,
    limit: LimitFilter = 50,
):

    return AuditQueryService.get_logs(
        collection_name="agent_execution_logs",
        session_id=session_id,
        visit_id=visit_id,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/escalations",
    response_model=AuditLogResponse,
)
def get_escalation_logs(
    session_id: SessionFilter = None,
    visit_id: VisitFilter = None,
    skip: SkipFilter = 0,
    limit: LimitFilter = 50,
):

    return AuditQueryService.get_logs(
        collection_name="escalation_logs",
        session_id=session_id,
        visit_id=visit_id,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/session/{session_id}",
    response_model=SessionAuditResponse,
)
def get_session_audit(
    session_id: Annotated[
        str,
        Path(min_length=1, max_length=100),
    ],
    limit: LimitFilter = 200,
):

    return AuditQueryService.get_session_audit(
        session_id=session_id,
        limit=limit,
    )