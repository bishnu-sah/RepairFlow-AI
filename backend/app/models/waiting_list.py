from datetime import date, datetime

from sqlalchemy import (
    String,
    Date,
    DateTime,
    ForeignKey,
    CheckConstraint,
    func
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.postgresql import Base


class WaitingList(Base):

    __tablename__ = "waiting_list"

    __table_args__ = (
        CheckConstraint(
            "status IN ('waiting', 'offered', "
            "'scheduled', 'declined')",
            name="ck_waiting_list_status"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id"),
        nullable=False,
        index=True
    )

    appliance_type: Mapped[str] = mapped_column(
        String(100), nullable=False
    )

    preferred_date: Mapped[date] = mapped_column(
        Date, nullable=False
    )

    preferred_slot: Mapped[str | None] = mapped_column(
        String(50), nullable=True
    )

    priority: Mapped[int] = mapped_column(default=1)

    status: Mapped[str] = mapped_column(
        String(20),
        default="waiting",
        server_default="waiting"
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )