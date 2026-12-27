from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Path
)

from sqlalchemy.orm import Session

from app.database.postgresql import get_db

from app.repositories.customer_repository import (
    CustomerRepository
)

from app.schemas.customer_schema import (
    CustomerResponse,
    CustomerListResponse
)


router = APIRouter(
    prefix="/customers",
    tags=["Customers"]
)


# =====================================
# GET ALL CUSTOMERS
# =====================================

@router.get(
    "",
    response_model=CustomerListResponse
)
def get_customers(
    db: Session = Depends(get_db)
):

    customers = CustomerRepository.get_all(db)

    return CustomerListResponse(
        total=len(customers),
        customers=[
            CustomerResponse.model_validate(customer)
            for customer in customers
        ]
    )


# =====================================
# GET CUSTOMER BY ID
# =====================================

@router.get(
    "/{customer_id}",
    response_model=CustomerResponse
)
def get_customer(
    customer_id: int = Path(gt=0),
    db: Session = Depends(get_db)
):

    customer = CustomerRepository.get_by_id(
        db,
        customer_id
    )

    if customer is None:

        raise HTTPException(
            status_code=404,
            detail="Customer not found"
        )

    return CustomerResponse.model_validate(
        customer
    )