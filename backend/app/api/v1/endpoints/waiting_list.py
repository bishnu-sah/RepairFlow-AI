from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Path
)

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.database.postgresql import get_db

from app.models.waiting_list import WaitingList
from app.models.customer import Customer
from app.models.technician_slot import TechnicianSlot

from app.repositories.waiting_list_repository import (
    WaitingListRepository
)

from app.services.waiting_list_service import (
    WaitingListService
)

from app.schemas.waiting_list_schema import (
    WaitingListItemResponse,
    WaitingListCollectionResponse,
    WaitingListCandidateResponse,
    WaitingListAcceptRequest,
    WaitingListActionResponse
)


router = APIRouter(
    prefix="/waiting-list",
    tags=["Waiting List"]
)


# =====================================
# BUILD WAITING LIST RESPONSE
# =====================================

def build_waiting_item(
    waiting: WaitingList,
    customer: Customer
) -> WaitingListItemResponse:

    return WaitingListItemResponse(
        id=waiting.id,
        customer_id=waiting.customer_id,
        customer_name=customer.name,
        appliance_type=waiting.appliance_type,
        preferred_date=waiting.preferred_date,
        preferred_slot=waiting.preferred_slot,
        priority=waiting.priority,
        status=waiting.status,
        created_at=waiting.created_at
    )


# =====================================
# GET WAITING LIST
# =====================================

@router.get(
    "",
    response_model=WaitingListCollectionResponse
)
def get_waiting_list(
    status: str | None = None,
    db: Session = Depends(get_db)
):

    allowed_statuses = {
        "waiting",
        "offered",
        "scheduled",
        "declined"
    }

    if (
        status is not None
        and status not in allowed_statuses
    ):
        raise HTTPException(
            status_code=400,
            detail="Invalid waiting list status"
        )

    statement = (
        select(WaitingList, Customer)
        .join(
            Customer,
            WaitingList.customer_id == Customer.id
        )
    )

    if status is not None:

        statement = statement.where(
            WaitingList.status == status
        )

    statement = statement.order_by(
        WaitingList.priority.desc(),
        WaitingList.created_at,
        WaitingList.id
    )

    records = db.execute(statement).all()

    customers = [
        build_waiting_item(waiting, customer)
        for waiting, customer in records
    ]

    return WaitingListCollectionResponse(
        total=len(customers),
        customers=customers
    )


# =====================================
# GET ELIGIBLE CANDIDATES
# =====================================

@router.get(
    "/candidates/{slot_id}",
    response_model=list[WaitingListCandidateResponse]
)
def get_candidates(
    slot_id: int = Path(gt=0),
    db: Session = Depends(get_db)
):

    slot = db.get(
        TechnicianSlot,
        slot_id
    )

    if slot is None:

        raise HTTPException(
            status_code=404,
            detail="Technician slot not found"
        )

    candidates = WaitingListService.find_candidates(
        db,
        slot_id
    )

    return [
        WaitingListCandidateResponse.model_validate(
            candidate
        )
        for candidate in candidates
    ]


# =====================================
# GET INDIVIDUAL WAITING RECORD
# =====================================

@router.get(
    "/{waiting_id}",
    response_model=WaitingListItemResponse
)
def get_waiting_customer(
    waiting_id: int = Path(gt=0),
    db: Session = Depends(get_db)
):

    waiting = WaitingListRepository.get_by_id(
        db,
        waiting_id
    )

    if waiting is None:

        raise HTTPException(
            status_code=404,
            detail="Waiting list record not found"
        )

    customer = db.get(
        Customer,
        waiting.customer_id
    )

    if customer is None:

        raise HTTPException(
            status_code=404,
            detail="Customer not found"
        )

    return build_waiting_item(
        waiting,
        customer
    )


# =====================================
# ACCEPT WAITING LIST OFFER
# =====================================

@router.post(
    "/{waiting_id}/accept",
    response_model=WaitingListActionResponse
)
def accept_waiting_offer(
    request: WaitingListAcceptRequest,
    waiting_id: int = Path(gt=0),
    db: Session = Depends(get_db)
):

    try:

        with db.begin():

            waiting = WaitingListRepository.get_by_id(
                db,
                waiting_id
            )

            if waiting is None:

                raise HTTPException(
                    status_code=404,
                    detail="Waiting list record not found"
                )

            slot = db.get(
                TechnicianSlot,
                request.slot_id
            )

            if slot is None:

                raise HTTPException(
                    status_code=404,
                    detail="Technician slot not found"
                )

            result = WaitingListService.accept_offer(
                db,
                waiting_id,
                request.slot_id
            )

            if result.get("status") != "scheduled":

                raise HTTPException(
                    status_code=409,
                    detail=result.get(
                        "reason",
                        "Unable to allocate slot"
                    )
                )

            response = WaitingListActionResponse(
                status="scheduled",
                message="Appointment allocated successfully",
                result=result
            )

        return response

    except HTTPException:
        raise

    except ValueError as exc:

        raise HTTPException(
            status_code=409,
            detail=str(exc)
        ) from exc

    except IntegrityError as exc:

        raise HTTPException(
            status_code=409,
            detail="Appointment allocation conflict"
        ) from exc


# =====================================
# DECLINE WAITING LIST OFFER
# =====================================

@router.post(
    "/{waiting_id}/decline",
    response_model=WaitingListActionResponse
)
def decline_waiting_offer(
    waiting_id: int = Path(gt=0),
    db: Session = Depends(get_db)
):

    try:

        with db.begin():

            waiting = db.execute(
                select(WaitingList)
                .where(
                    WaitingList.id == waiting_id
                )
                .with_for_update()
            ).scalar_one_or_none()

            if waiting is None:

                raise HTTPException(
                    status_code=404,
                    detail="Waiting list record not found"
                )

            if waiting.status not in {
                "waiting",
                "offered"
            }:

                raise HTTPException(
                    status_code=409,
                    detail="Waiting list record cannot be declined"
                )

            WaitingListService.decline_offer(
                db,
                waiting_id
            )

            response = WaitingListActionResponse(
                status="declined",
                message="Offer declined successfully",
                result={
                    "waiting_id": waiting_id,
                    "status": "declined"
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