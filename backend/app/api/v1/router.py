from fastapi import APIRouter
from app.api.v1.endpoints import schedule
from app.api.v1.endpoints import dashboard
from app.api.v1.endpoints import waiting_list
from app.api.v1.endpoints import escalations
from app.api.v1.endpoints import logs
from app.api.v1.endpoints import (
    customers,
    visits,
    technicians,
    calls
)


api_router = APIRouter()
api_router.include_router(schedule.router)
api_router.include_router(waiting_list.router)
api_router.include_router(escalations.router)
api_router.include_router(dashboard.router)
api_router.include_router(logs.router)
# =====================================
# SYSTEM STATUS
# =====================================

@api_router.get(
    "/status",
    tags=["System"]
)
def api_status():

    return {
        "application": "RepairFlow AI",
        "api_version": "v1",
        "status": "active"
    }


# =====================================
# REGISTER BUSINESS ROUTERS
# =====================================

api_router.include_router(
    customers.router
)

api_router.include_router(
    visits.router
)

api_router.include_router(
    technicians.router
)

api_router.include_router(
    calls.router
)