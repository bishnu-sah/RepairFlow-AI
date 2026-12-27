from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.models import (
    Customer,
    Visit,
    Technician,
    TechnicianSlot,
    WaitingList,
    FinalSchedule,
    HumanReviewTask,
)


class DashboardService:

    VISIT_STATUSES = (
        "booked",
        "confirmed",
        "scheduled",
        "cancelled",
        "reschedule_requested",
        "completed",
        "human_review",
    )

    @staticmethod
    def get_tomorrow_date() -> date:
        return (
            datetime.now(ZoneInfo("Asia/Kolkata")).date()
            + timedelta(days=1)
        )

    @staticmethod
    def get_dashboard(
        db: Session,
        schedule_date: date,
    ) -> dict:

        # 1. Total customers
        total_customers = db.scalar(
            select(func.count(Customer.id))
        ) or 0

        # 2. Visit status distribution
        visit_rows = db.execute(
            select(
                Visit.status,
                func.count(Visit.id),
            )
            .where(Visit.visit_date == schedule_date)
            .group_by(Visit.status)
        ).all()

        status_counts = {
            status: count
            for status, count in visit_rows
        }

        total_visits = sum(status_counts.values())

        # 3. Active technicians
        active_technicians = db.scalar(
            select(func.count(Technician.id))
            .where(Technician.is_active.is_(True))
        ) or 0

        # 4. Waiting customers
        waiting_customers = db.scalar(
            select(
                func.count(
                    func.distinct(WaitingList.customer_id)
                )
            )
            .join(
                Customer,
                Customer.id == WaitingList.customer_id,
            )
            .where(
                WaitingList.preferred_date == schedule_date,
                WaitingList.status.in_(
                    ["waiting", "offered"]
                ),
                Customer.do_not_call.is_(False),
            )
        ) or 0

        # 5. Unresolved escalations
        pending_escalations = db.scalar(
            select(func.count(HumanReviewTask.id))
            .join(
                Visit,
                Visit.id == HumanReviewTask.visit_id,
            )
            .where(
                Visit.visit_date == schedule_date,
                HumanReviewTask.status.in_(
                    ["pending", "in_review"]
                ),
            )
        ) or 0

        # 6. Urgent escalations
        urgent_escalations = db.scalar(
            select(func.count(HumanReviewTask.id))
            .join(
                Visit,
                Visit.id == HumanReviewTask.visit_id,
            )
            .where(
                Visit.visit_date == schedule_date,
                HumanReviewTask.priority == "urgent",
                HumanReviewTask.status.in_(
                    ["pending", "in_review"]
                ),
            )
        ) or 0

        # 7. Technician workload
        technicians = db.scalars(
            select(Technician)
            .where(Technician.is_active.is_(True))
            .order_by(Technician.id)
        ).all()

        technician_workload = []

        total_slots = 0
        available_slots = 0

        for technician in technicians:

            slot_rows = db.execute(
                select(
                    TechnicianSlot,
                    FinalSchedule.id,
                )
                .outerjoin(
                    FinalSchedule,
                    FinalSchedule.slot_id
                    == TechnicianSlot.id,
                )
                .where(
                    TechnicianSlot.technician_id
                    == technician.id,
                    TechnicianSlot.slot_date
                    == schedule_date,
                )
            ).all()

            technician_total = len(slot_rows)

            technician_assigned = sum(
                1
                for slot, assignment_id in slot_rows
                if assignment_id is not None
            )

            technician_available = sum(
                1
                for slot, assignment_id in slot_rows
                if (
                    slot.is_available
                    and assignment_id is None
                )
            )

            utilization = (
                round(
                    technician_assigned
                    / technician_total * 100,
                    2,
                )
                if technician_total
                else 0.0
            )

            total_slots += technician_total
            available_slots += technician_available

            technician_workload.append({
                "technician_id": technician.id,
                "technician_name": technician.name,
                "specialization": technician.specialization,
                "total_slots": technician_total,
                "assigned_slots": technician_assigned,
                "available_slots": technician_available,
                "utilization_percentage": utilization,
            })

        # 8. Visit status distribution
        visit_status_distribution = [
            {
                "status": status,
                "count": status_counts.get(status, 0),
            }
            for status in DashboardService.VISIT_STATUSES
        ]

        # 9. Final dashboard response
        return {
            "schedule_date": schedule_date,

            "statistics": {
                "total_customers": total_customers,
                "total_visits": total_visits,
                "booked_visits": status_counts.get(
                    "booked", 0
                ),
                "confirmed_visits": status_counts.get(
                    "confirmed", 0
                ),
                "scheduled_visits": status_counts.get(
                    "scheduled", 0
                ),
                "cancelled_visits": status_counts.get(
                    "cancelled", 0
                ),
                "reschedule_requests": status_counts.get(
                    "reschedule_requested", 0
                ),
                "completed_visits": status_counts.get(
                    "completed", 0
                ),
                "active_technicians": active_technicians,
                "waiting_customers": waiting_customers,
                "pending_escalations": pending_escalations,
                "urgent_escalations": urgent_escalations,
                "total_slots": total_slots,
                "available_slots": available_slots,
            },

            "visit_status_distribution":
                visit_status_distribution,

            "technician_workload":
                technician_workload,
        }