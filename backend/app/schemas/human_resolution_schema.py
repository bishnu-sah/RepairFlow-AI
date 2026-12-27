from typing import Literal

from pydantic import (
    BaseModel,
    Field,
    ConfigDict,
    model_validator
)


class HumanResolution(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    action: Literal[
        "contact_customer",
        "assign_safety_support",
        "cancel_visit",
        "reschedule_visit",
        "resolve_query"
    ]

    operator_name: str = Field(
        min_length=1,
        max_length=100
    )

    notes: str = Field(
        min_length=5,
        max_length=2000
    )

    new_slot_id: int | None = Field(
        default=None,
        gt=0
    )

    @model_validator(mode="after")
    def validate_action(self):

        if self.action == "reschedule_visit":

            if self.new_slot_id is None:

                raise ValueError(
                    "new_slot_id is required "
                    "for rescheduling"
                )

        elif self.new_slot_id is not None:

            raise ValueError(
                "new_slot_id is only allowed "
                "for rescheduling"
            )

        return self