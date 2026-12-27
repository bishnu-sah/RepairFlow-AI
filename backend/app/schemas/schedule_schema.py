from datetime import date

from pydantic import BaseModel, Field


class ScheduleResponse(BaseModel):

    visit_id: int
    customer_name: str
    appliance_type: str
    technician_name: str
    visit_date: date
    start_time: str
    end_time: str
    status: str
    decision_reason: str


class ScheduleListResponse(BaseModel):

    schedule_date: date
    total: int
    schedules: list[ScheduleResponse]


class AvailableSlotResponse(BaseModel):

    slot_id: int
    technician_id: int
    technician_name: str
    date: date
    start_time: str
    end_time: str


class AvailableSlotListResponse(BaseModel):

    total: int
    slots: list[AvailableSlotResponse]


class RescheduleRequest(BaseModel):

    new_slot_id: int = Field(gt=0)