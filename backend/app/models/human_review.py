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


class HumanReviewTask(Base):

    __tablename__ = "human_review_tasks"

    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'in_review', 'resolved')",
            name="ck_human_review_status"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    visit_id: Mapped[int] = mapped_column(
        ForeignKey("visits.id"),
        nullable=False,
        index=True
    )

    thread_id: Mapped[str] = mapped_column(
        String(100), nullable=False, index=True
    )

    reason: Mapped[str] = mapped_column(
        Text, nullable=False
    )

    priority: Mapped[str] = mapped_column(
        String(20),
        default="normal",
        server_default="normal"
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="pending",
        server_default="pending"
    )

    assigned_to: Mapped[str | None] = mapped_column(
        String(100), nullable=True
    )

    resolution: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )