from typing import Literal

from pydantic import BaseModel, Field


class CustomerDetails(BaseModel):

    intent: Literal[
        "confirm",
        "cancel",
        "reschedule",
        "question",
        "opt_out",
        "unknown"
    ] = Field(
        description="Customer's current intent"
    )

    appliance_type: str | None = Field(
        default=None,
        description="Type of appliance mentioned"
    )

    problem_description: str | None = Field(
        default=None,
        description="Appliance problem in simple English"
    )

    landmark: str | None = Field(
        default=None,
        description="Nearby landmark provided by customer"
    )

    preferred_date: str | None = Field(
        default=None,
        description="Date in YYYY-MM-DD format if known"
    )

    preferred_slot: str | None = Field(
        default=None,
        description="Explicit time range in HH:MM-HH:MM format"
    )

    urgency: Literal[
        "normal",
        "high",
        "urgent"
    ] = "normal"

    language: Literal[
        "en",
        "hi",
        "mixed",
        "unknown"
    ] = "unknown"

    requires_human: bool = False

    escalation_reason: str | None = None

    customer_question: str | None = None

    do_not_call: bool = False

    missing_fields: list[str] = Field(
        default_factory=list
    )

    clarification_question: str | None = None