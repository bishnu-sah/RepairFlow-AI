from datetime import datetime

from sqlalchemy import (
    String,
    Text,
    DateTime,
    ForeignKey,
    CheckConstraint,
    func
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.postgresql import Base


class CallResponse(Base):

    __tablename__ = "call_responses"

    __table_args__ = (
        CheckConstraint(
            "call_status IN ('answered', 'no_answer', "
            "'invalid_input', 'failed', 'opted_out')",
            name="ck_call_status"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    visit_id: Mapped[int] = mapped_column(
        ForeignKey("visits.id"),
        nullable=False,
        index=True
    )

    session_id: Mapped[str] = mapped_column(
        String(100), nullable=False, index=True
    )

    event_id: Mapped[str] = mapped_column(
        String(100), nullable=False, unique=True
    )

    dtmf_input: Mapped[str | None] = mapped_column(
        String(10), nullable=True
    )

    response: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    intent: Mapped[str | None] = mapped_column(
        String(30), nullable=True
    )

    call_status: Mapped[str] = mapped_column(
        String(30), nullable=False
    )

    attempt_number: Mapped[int] = mapped_column(
        default=1
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )