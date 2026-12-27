
from typing import Literal, Any

from pydantic import (
    BaseModel,
    Field,
    ConfigDict
)


class StartCallRequest(BaseModel):

    model_config = ConfigDict(
        extra="forbid"
    )

    visit_id: int = Field(gt=0)

    language: Literal["en", "hi"] | None = None


class CallRespondRequest(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    event_id: str = Field(
        min_length=1,
        max_length=100
    )

    response_type: Literal[
        "dtmf",
        "text",
        "no_answer",
        "slot_selection"
    ]

    dtmf_input: str | None = Field(
        default=None,
        max_length=10
    )

    customer_input: str | None = Field(
        default=None,
        max_length=4000
    )

    requested_slot_id: int | None = Field(
        default=None,
        gt=0
    )

    from pydantic import model_validator

    @model_validator(mode="after")
    def validate_response(self):

        values = {
            "dtmf_input": self.dtmf_input,
            "customer_input": self.customer_input,
            "requested_slot_id": self.requested_slot_id
        }

        expected_field = {
            "dtmf": "dtmf_input",
            "text": "customer_input",
            "slot_selection": "requested_slot_id",
            "no_answer": None
        }[self.response_type]

        for field, value in values.items():

            if field == expected_field:

                if value is None or value == "":
                    raise ValueError(
                        f"{field} is required"
                    )

            elif value is not None:

                raise ValueError(
                    f"{field} is not allowed "
                    f"for {self.response_type}"
                )

        return self


class ConversationMessageResponse(BaseModel):

    speaker: Literal["customer", "agent"]
    message: str
    language: str


class CallStateResponse(BaseModel):

    session_id: str
    thread_id: str
    visit_id: int
    customer_id: int
    customer_name: str

    current_agent: str
    workflow_status: str
    next_action: str

    intent: str = "unknown"
    appointment_intent: str = "unknown"

    agent_response: str = ""

    requires_human: bool = False
    human_task_id: int | None = None

    urgency: str = "normal"

    extracted_details: dict[str, Any] = Field(
        default_factory=dict
    )

    available_slots: list[dict[str, Any]] = Field(
        default_factory=list
    )

    decision: str | None = None
    decision_reason: str | None = None

    decision_result: dict[str, Any] = Field(
        default_factory=dict
    )

    conversation: list[
        ConversationMessageResponse
    ] = Field(default_factory=list)
class CallQueueItem(BaseModel):

    visit_id: int
    customer_id: int
    customer_name: str
    phone: str
    appliance_type: str
    language: str


class CallQueueResponse(BaseModel):

    total: int
    queue: list[CallQueueItem]