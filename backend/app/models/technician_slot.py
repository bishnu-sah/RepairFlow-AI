from datetime import date, time

from sqlalchemy import (
    Date,
    Time,
    ForeignKey,
    UniqueConstraint,
    CheckConstraint
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.postgresql import Base


class TechnicianSlot(Base):

    __tablename__ = "technician_slots"

    __table_args__ = (
        UniqueConstraint(
            "technician_id",
            "slot_date",
            "start_time",
            name="uq_technician_slot"
        ),
        CheckConstraint(
            "end_time > start_time",
            name="ck_valid_slot_time"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    technician_id: Mapped[int] = mapped_column(
        ForeignKey("technicians.id"),
        nullable=False,
        index=True
    )

    slot_date: Mapped[date] = mapped_column(
        Date, nullable=False, index=True
    )

    start_time: Mapped[time] = mapped_column(
        Time, nullable=False
    )

    end_time: Mapped[time] = mapped_column(
        Time, nullable=False
    )

    is_available: Mapped[bool] = mapped_column(
        default=True,
        server_default="true"
    )