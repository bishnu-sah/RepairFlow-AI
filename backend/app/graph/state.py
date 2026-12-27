from typing import TypedDict, Annotated, Literal
from operator import add


class ConversationMessage(TypedDict):

    speaker: Literal["customer", "agent"]
    message: str
    language: str


class ExtractedDetails(TypedDict, total=False):

    appliance_type: str | None
    problem_description: str | None
    landmark: str | None
    preferred_date: str | None
    preferred_slot: str | None
    urgency: str
    missing_fields: list[str]


class AgentState(TypedDict, total=False):

    # Session information
    session_id: str
    thread_id: str
    event_id: str
    event_fingerprint: str

    # Customer information
    customer_id: int
    customer_name: str
    visit_id: int
    phone: str
    language: str

    # Calling agent
    dtmf_input: str | None
    no_answer: bool
    call_status: str
    attempt_number: int

    # Customer conversation
    customer_input: str

    conversation: Annotated[
        list[ConversationMessage],
        add
    ]

    agent_response: str

    # Customer intent
    intent: Literal[
        "confirm",
        "cancel",
        "reschedule",
        "question",
        "opt_out",
        "unknown"
    ]

    # Original appointment intent
    appointment_intent: Literal[
        "confirm",
        "cancel",
        "reschedule",
        "unknown"
    ]

    # Detail agent
    extracted_details: ExtractedDetails
    clarification_count: int
    details_complete: bool

    # RAG pipeline
    rag_query: str
    retrieved_context: list[dict]
    rag_answer: str
    rag_answer_found: bool
    rag_source_ids: list[str]

    # Scheduling
    requested_slot_id: int | None
    released_slot_id: int | None
    available_slots: list[dict]

    # Waiting list
    waiting_candidate: dict | None
    waiting_list_result: dict

    # Human-in-the-loop
    requires_human: bool
    escalation_reason: str
    escalation_priority: str
    human_task_id: int | None
    human_resolution: dict | None

    # Safety and preferences
    urgency: str
    do_not_call: bool

    # Decision agent
    decision: str
    decision_reason: str
    decision_result: dict

    # Workflow management
    current_agent: str
    next_action: str
    workflow_status: str

    # Error handling
    errors: Annotated[list[str], add]


def create_initial_state(

    session_id: str,
    visit_id: int,
    customer_id: int,
    customer_name: str,
    phone: str,
    language: str = "en"

) -> AgentState:

    return {

        # Session information
        "session_id": session_id,
        "thread_id": session_id,
        "event_id": "",
        "event_fingerprint": "",

        # Customer information
        "visit_id": visit_id,
        "customer_id": customer_id,
        "customer_name": customer_name,
        "phone": phone,
        "language": language,

        # Calling agent
        "dtmf_input": None,
        "no_answer": False,
        "attempt_number": 1,

        # Conversation
        "conversation": [],

        # Customer intent
        "intent": "unknown",
        "appointment_intent": "unknown",

        # Detail agent
        "extracted_details": {},
        "clarification_count": 0,
        "details_complete": False,

        # RAG pipeline
        "rag_query": "",
        "rag_answer": "",
        "retrieved_context": [],
        "rag_answer_found": False,
        "rag_source_ids": [],

        # Scheduling
        "requested_slot_id": None,
        "released_slot_id": None,
        "available_slots": [],

        # Waiting list
        "waiting_candidate": None,
        "waiting_list_result": {},

        # Human-in-the-loop
        "requires_human": False,
        "escalation_reason": "",
        "escalation_priority": "normal",
        "human_task_id": None,
        "human_resolution": None,

        # Safety and preferences
        "urgency": "normal",
        "do_not_call": False,

        # Decision agent
        "decision_result": {},

        # Workflow management
        "current_agent": "calling_agent",
        "next_action": "start_call",
        "workflow_status": "initialized",

        # Error handling
        "errors": []
    }