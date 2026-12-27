from datetime import datetime

from sqlalchemy import (
    ForeignKey,
    Text,
    DateTime,
    UniqueConstraint,
    func
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.postgresql import Base


class FinalSchedule(Base):

    __tablename__ = "final_schedule"

    __table_args__ = (
        UniqueConstraint(
            "slot_id",
            name="uq_schedule_slot"
        ),
        UniqueConstraint(
            "visit_id",
            name="uq_schedule_visit"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    visit_id: Mapped[int] = mapped_column(
        ForeignKey("visits.id"),
        nullable=False
    )

    slot_id: Mapped[int] = mapped_column(
        ForeignKey("technician_slots.id"),
        nullable=False
    )

    decision_reason: Mapped[str] = mapped_column(
        Text, nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )