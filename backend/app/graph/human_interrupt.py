from langgraph.types import interrupt

from app.graph.state import AgentState


def human_interrupt_node(state: AgentState) -> dict:

    task_id = state.get("human_task_id")

    if task_id is None:

        raise ValueError(
            "Human review task ID is required"
        )

    # Information presented to the human operator
    review_payload = {
        "type": "human_review",

        "task_id": task_id,

        "session_id": state["session_id"],

        "thread_id": state["thread_id"],

        "visit_id": state["visit_id"],

        "customer_id": state["customer_id"],

        "customer_name": state["customer_name"],

        "reason": state.get(
            "escalation_reason",
            "Human assistance required"
        ),

        "priority": state.get(
            "escalation_priority",
            "normal"
        ),

        "urgency": state.get(
            "urgency",
            "normal"
        ),

        "extracted_details": state.get(
            "extracted_details",
            {}
        ),

        "appointment_intent": state.get(
            "appointment_intent",
            "unknown"
        ),

        "allowed_actions": [
            "contact_customer",
            "assign_safety_support",
            "cancel_visit",
            "reschedule_visit",
            "resolve_query"
        ]
    }

    # Pause LangGraph execution.
    # Execution resumes when an operator submits a decision.
    human_response = interrupt(review_payload)

    if not isinstance(human_response, dict):

        raise ValueError(
            "Human response must be a dictionary"
        )

    # Store the proposed resolution.
    # Business operations will be implemented separately.
    return {
        "current_agent": "human_interrupt",

        "human_resolution": human_response,

        "requires_human": True,

        "next_action": "await_resolution_processing",

        "workflow_status": "resolution_received"
    }