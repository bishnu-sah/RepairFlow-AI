from datetime import datetime

from sqlalchemy import (
    String,
    Boolean,
    DateTime,
    func
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.postgresql import Base


class Customer(Base):

    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(
        primary_key=True
    )

    name: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    phone: Mapped[str] = mapped_column(
        String(20),
        unique=True,
        nullable=False
    )

    address: Mapped[str] = mapped_column(
        String(500),
        nullable=False
    )

    landmark: Mapped[str | None] = mapped_column(
        String(200),
        nullable=True
    )

    preferred_language: Mapped[str] = mapped_column(
        String(10),
        default="en"
    )

    do_not_call: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default="false"
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )