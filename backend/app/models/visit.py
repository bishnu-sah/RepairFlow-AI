from datetime import date, datetime

from sqlalchemy import (
    String,
    Date,
    DateTime,
    ForeignKey,
    Text,
    CheckConstraint,
    func
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.postgresql import Base


class Visit(Base):

    __tablename__ = "visits"

    __table_args__ = (
        CheckConstraint(
            "status IN ('booked', 'confirmed', "
            "'cancelled', 'reschedule_requested', "
            "'scheduled', 'completed', 'human_review')",
            name="ck_visit_status"
        ),
    )

    id: Mapped[int] = mapped_column(
        primary_key=True
    )

    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id"),
        nullable=False,
        index=True
    )

    appliance_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    problem_description: Mapped[str | None] = (
        mapped_column(Text, nullable=True)
    )

    visit_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        index=True
    )

    preferred_slot: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True
    )

    status: Mapped[str] = mapped_column(
        String(30),
        default="booked",
        server_default="booked"
    )

    urgency: Mapped[str] = mapped_column(
        String(20),
        default="normal",
        server_default="normal"
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )