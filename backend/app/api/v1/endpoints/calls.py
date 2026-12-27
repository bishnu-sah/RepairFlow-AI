import logging

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Path
)

from sqlalchemy.orm import Session

from app.database.postgresql import get_db

from app.api.dependencies import get_graph

from app.services.calling_service import (
    CallingService
)

from app.services.call_workflow_service import (
    CallWorkflowService,
    WorkflowError
)

from app.schemas.call_schema import (
    CallQueueItem,
    CallQueueResponse,
    StartCallRequest,
    CallRespondRequest,
    CallStateResponse
)


logger = logging.getLogger(__name__)


router = APIRouter(
    prefix="/calls",
    tags=["Call Simulation"]
)


# =====================================
# GET TOMORROW'S CALL QUEUE
# =====================================

@router.get(
    "/queue",
    response_model=CallQueueResponse
)
def get_call_queue(
    db: Session = Depends(get_db)
):

    queue = CallingService.get_call_queue(db)

    return CallQueueResponse(
        total=len(queue),
        queue=[
            CallQueueItem.model_validate(item)
            for item in queue
        ]
    )


# =====================================
# START AI CALL SESSION
# =====================================

@router.post(
    "/start",
    response_model=CallStateResponse
)
def start_call(
    request: StartCallRequest,
    db: Session = Depends(get_db),
    graph=Depends(get_graph)
):

    try:

        return CallWorkflowService.start_call(
            graph=graph,
            db=db,
            request=request
        )

    except WorkflowError as error:

        raise HTTPException(
            status_code=error.status_code,
            detail=str(error)
        ) from error

    except Exception as error:

        logger.exception(
            "Failed to initialize call for visit %s",
            request.visit_id
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to initialize call session"
        ) from error


# =====================================
# PROCESS CUSTOMER RESPONSE
# =====================================

@router.post(
    "/{session_id}/respond",
    response_model=CallStateResponse
)
def respond_to_call(
    request: CallRespondRequest,
    session_id: str = Path(
        min_length=1,
        max_length=100
    ),
    graph=Depends(get_graph)
):

    try:

        return CallWorkflowService.respond(
            graph=graph,
            session_id=session_id,
            request=request
        )

    except WorkflowError as error:

        raise HTTPException(
            status_code=error.status_code,
            detail=str(error)
        ) from error

    except Exception as error:

        logger.exception(
            "Failed to process response for session %s",
            session_id
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to process customer response"
        ) from error
        # =====================================
# GET PERSISTENT CALL SESSION
# =====================================

@router.get(
    "/{session_id}",
    response_model=CallStateResponse
)
def get_call_session(
    session_id: str = Path(
        min_length=1,
        max_length=100
    ),
    graph=Depends(get_graph)
):

    try:

        return CallWorkflowService.get_session(
            graph=graph,
            session_id=session_id
        )

    except WorkflowError as error:

        raise HTTPException(
            status_code=error.status_code,
            detail=str(error)
        ) from error

    except Exception as error:

        logger.exception(
            "Failed to retrieve call session %s",
            session_id
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve call session"
        ) from error