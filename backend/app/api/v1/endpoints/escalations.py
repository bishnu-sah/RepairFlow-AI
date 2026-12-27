import logging

from typing import Literal

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Path
)

from sqlalchemy import select, case
from sqlalchemy.orm import Session

from langgraph.types import Command

from app.database.postgresql import get_db
from app.api.dependencies import get_graph

from app.models import HumanReviewTask
from app.models.visit import Visit
from app.models.customer import Customer

from app.repositories.human_review_repository import (
    HumanReviewRepository
)

from app.services.human_review_service import (
    HumanReviewService
)

from app.services.call_workflow_service import (
    CallWorkflowService,
    workflow_lock
)

from app.schemas.escalation_schema import (
    EscalationResponse,
    EscalationListResponse,
    AssignEscalationRequest,
    ResolveEscalationRequest,
    EscalationActionResponse
)


logger = logging.getLogger(__name__)


router = APIRouter(
    prefix="/escalations",
    tags=["Human Escalations"]
)


EscalationStatus = Literal[
    "pending",
    "in_review",
    "resolved"
]

EscalationPriority = Literal[
    "normal",
    "high",
    "urgent"
]


# =====================================
# BUILD ESCALATION COLLECTION
# =====================================

def build_collection(records):

    escalations = [
        EscalationResponse.model_validate(record)
        for record in records
    ]

    return EscalationListResponse(
        total=len(escalations),
        escalations=escalations
    )


# =====================================
# GET ALL ESCALATIONS
# =====================================

@router.get(
    "",
    response_model=EscalationListResponse
)
def get_escalations(
    status: EscalationStatus | None = None,
    priority: EscalationPriority | None = None,
    db: Session = Depends(get_db)
):

    statement = select(HumanReviewTask)

    if status is not None:

        statement = statement.where(
            HumanReviewTask.status == status
        )

    if priority is not None:

        statement = statement.where(
            HumanReviewTask.priority == priority
        )

    priority_order = case(
        (HumanReviewTask.priority == "urgent", 0),
        (HumanReviewTask.priority == "high", 1),
        else_=2
    )

    statement = statement.order_by(
        priority_order,
        HumanReviewTask.created_at,
        HumanReviewTask.id
    )

    records = db.execute(
        statement
    ).scalars().all()

    return build_collection(records)


# =====================================
# GET UNRESOLVED ESCALATIONS
# =====================================

@router.get(
    "/pending",
    response_model=EscalationListResponse
)
def get_pending_escalations(
    db: Session = Depends(get_db)
):

    priority_order = case(
        (HumanReviewTask.priority == "urgent", 0),
        (HumanReviewTask.priority == "high", 1),
        else_=2
    )

    statement = (
        select(HumanReviewTask)
        .where(
            HumanReviewTask.status.in_(
                ["pending", "in_review"]
            )
        )
        .order_by(
            priority_order,
            HumanReviewTask.created_at,
            HumanReviewTask.id
        )
    )

    records = db.execute(
        statement
    ).scalars().all()

    return build_collection(records)


# =====================================
# GET INDIVIDUAL ESCALATION
# =====================================

@router.get(
    "/{task_id}",
    response_model=EscalationResponse
)
def get_escalation(
    task_id: int = Path(gt=0),
    db: Session = Depends(get_db)
):

    task = HumanReviewRepository.get_by_id(
        db,
        task_id
    )

    if task is None:

        raise HTTPException(
            status_code=404,
            detail="Human review task not found"
        )

    return EscalationResponse.model_validate(
        task
    )


# =====================================
# ASSIGN HUMAN REVIEW TASK
# =====================================

@router.post(
    "/{task_id}/assign",
    response_model=EscalationActionResponse
)
def assign_escalation(
    request: AssignEscalationRequest,
    task_id: int = Path(gt=0),
    db: Session = Depends(get_db)
):

    try:

        with db.begin():

            task = db.execute(
                select(HumanReviewTask)
                .where(
                    HumanReviewTask.id == task_id
                )
                .with_for_update()
            ).scalar_one_or_none()

            if task is None:

                raise HTTPException(
                    status_code=404,
                    detail="Human review task not found"
                )

            if task.status != "pending":

                raise HTTPException(
                    status_code=409,
                    detail="Task is not pending"
                )

            HumanReviewService.assign_task(
                db,
                task_id,
                request.operator_name
            )

            response = EscalationActionResponse(
                task_id=task_id,
                status="in_review",
                message="Task assigned successfully",
                requires_human=True,
                result={
                    "assigned_to": request.operator_name
                }
            )

        return response

    except HTTPException:
        raise

    except ValueError as exc:

        raise HTTPException(
            status_code=409,
            detail=str(exc)
        ) from exc


# =====================================
# RESOLVE AND RESUME WORKFLOW
# =====================================

@router.post(
    "/{task_id}/resolve",
    response_model=EscalationActionResponse
)
def resolve_escalation(
    request: ResolveEscalationRequest,
    task_id: int = Path(gt=0),
    db: Session = Depends(get_db),
    graph=Depends(get_graph)
):

    try:

        with workflow_lock:

            # Validate task before resuming graph.
            with db.begin():

                task = HumanReviewRepository.get_by_id(
                    db,
                    task_id
                )

                if task is None:

                    raise HTTPException(
                        status_code=404,
                        detail="Human review task not found"
                    )

                if task.status != "in_review":

                    raise HTTPException(
                        status_code=409,
                        detail="Task must be assigned before resolution"
                    )

                if task.assigned_to != request.operator_name:

                    raise HTTPException(
                        status_code=409,
                        detail="Task is assigned to another operator"
                    )

                visit = db.get(
                    Visit,
                    task.visit_id
                )

                if visit is None:

                    raise HTTPException(
                        status_code=404,
                        detail="Visit not found"
                    )

                customer = db.get(
                    Customer,
                    visit.customer_id
                )

                if customer is None:

                    raise HTTPException(
                        status_code=404,
                        detail="Customer not found"
                    )

                if visit.status != "human_review":

                    raise HTTPException(
                        status_code=409,
                        detail="Visit is not awaiting human review"
                    )

                if (
                    task.priority == "urgent"
                    or visit.urgency == "urgent"
                ):

                    if request.action not in {
                        "assign_safety_support",
                        "cancel_visit"
                    }:

                        raise HTTPException(
                            status_code=409,
                            detail="Urgent case requires a safety action"
                        )

                if (
                    customer.do_not_call
                    and request.action == "contact_customer"
                ):

                    raise HTTPException(
                        status_code=409,
                        detail="Customer has opted out of calls"
                    )

                thread_id = task.thread_id
                visit_id = task.visit_id

            # End database transaction before
            # graph execution opens its own transaction.

            config = CallWorkflowService.get_config(
                thread_id
            )

            snapshot = graph.get_state(config)

            if not snapshot.values:

                raise HTTPException(
                    status_code=409,
                    detail="Workflow checkpoint not found"
                )

            if (
                snapshot.values.get("human_task_id")
                != task_id
            ):

                raise HTTPException(
                    status_code=409,
                    detail="Workflow task mismatch"
                )

            if (
                snapshot.values.get("visit_id")
                != visit_id
            ):

                raise HTTPException(
                    status_code=409,
                    detail="Workflow visit mismatch"
                )

            if "human_interrupt" not in snapshot.next:

                raise HTTPException(
                    status_code=409,
                    detail="Workflow is not paused for human review"
                )

            resolution_payload = request.model_dump(
                mode="json"
            )

            result = graph.invoke(
                Command(
                    resume=resolution_payload
                ),
                config=config
            )

            workflow_status = result.get(
                "workflow_status"
            )

            if workflow_status not in {
                "completed",
                "awaiting_manual_action"
            }:

                raise HTTPException(
                    status_code=409,
                    detail=(
                        "Human resolution failed. "
                        "Inspect workflow and task state."
                    )
                )

            # Reload persisted task status.
            db.expire_all()

            updated_task = HumanReviewRepository.get_by_id(
                db,
                task_id
            )

            if updated_task is None:

                raise HTTPException(
                    status_code=500,
                    detail="Unable to retrieve updated task"
                )

            return EscalationActionResponse(
                task_id=task_id,
                status=updated_task.status,
                message=result.get(
                    "agent_response",
                    "Human action processed"
                ),
                requires_human=result.get(
                    "requires_human",
                    True
                ),
                result={
                    "workflow_status": workflow_status,
                    "decision": result.get("decision"),
                    "decision_reason": result.get(
                        "decision_reason"
                    ),
                    "decision_result": (
                        result.get("decision_result") or {}
                    )
                }
            )

    except HTTPException:
        raise

    except ValueError as exc:

        raise HTTPException(
            status_code=409,
            detail=str(exc)
        ) from exc

    except Exception as exc:

        logger.exception(
            "Unable to resolve human review task %s",
            task_id
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to resume human review workflow"
        ) from exc