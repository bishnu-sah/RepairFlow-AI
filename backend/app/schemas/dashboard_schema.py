from datetime import date

from pydantic import BaseModel, Field


class DashboardStatistics(BaseModel):

    total_customers: int = Field(ge=0)
    total_visits: int = Field(ge=0)

    booked_visits: int = Field(ge=0)
    confirmed_visits: int = Field(ge=0)
    scheduled_visits: int = Field(ge=0)
    cancelled_visits: int = Field(ge=0)
    reschedule_requests: int = Field(ge=0)
    completed_visits: int = Field(ge=0)

    active_technicians: int = Field(ge=0)
    waiting_customers: int = Field(ge=0)

    pending_escalations: int = Field(ge=0)
    urgent_escalations: int = Field(ge=0)

    total_slots: int = Field(ge=0)
    available_slots: int = Field(ge=0)


class VisitStatusCount(BaseModel):

    status: str
    count: int = Field(ge=0)


class TechnicianWorkload(BaseModel):

    technician_id: int
    technician_name: str
    specialization: str

    total_slots: int = Field(ge=0)
    assigned_slots: int = Field(ge=0)
    available_slots: int = Field(ge=0)

    utilization_percentage: float = Field(
        ge=0,
        le=100
    )


class DashboardResponse(BaseModel):

    schedule_date: date

    statistics: DashboardStatistics

    visit_status_distribution: list[
        VisitStatusCount
    ]

    technician_workload: list[
        TechnicianWorkload
    ]