import logging

from app.graph.state import AgentState

from app.database.postgresql import SessionLocal

from app.services.calling_service import CallingService

from app.services.audit_service import AuditService


logger = logging.getLogger(__name__)


def calling_agent(state: AgentState) -> dict:

    session_id = state["session_id"]
    visit_id = state["visit_id"]
    language = state.get("language", "en")

    dtmf_input = state.get("dtmf_input")
    no_answer = state.get("no_answer", False)
    attempt_number = state.get("attempt_number", 1)

    # Initial call prompt
    if state.get("next_action") == "start_call":

        prompt = CallingService.get_call_prompt(
            language=language
        )

        return {
            "current_agent": "calling_agent",
            "agent_response": prompt,
            "next_action": "await_response",
            "workflow_status": "awaiting_input",
            "conversation": [
                {
                    "speaker": "agent",
                    "message": prompt,
                    "language": language
                }
            ]
        }

    # Process customer response
    event_id = state.get("event_id")

    if not event_id:
        raise ValueError("event_id is required")

    try:

        with SessionLocal.begin() as db:

            result = CallingService.process_response(
                db=db,
                visit_id=visit_id,
                session_id=session_id,
                event_id=event_id,
                dtmf_input=dtmf_input,
                no_answer=no_answer,
                attempt_number=attempt_number
            )

    except Exception:

        logger.exception(
            "Calling agent database operation failed"
        )

        return {
            "current_agent": "calling_agent",
            "workflow_status": "failed",
            "next_action": "end_call",
            "errors": [
                "Unable to process customer response"
            ]
        }

    # Ignore duplicate events
    if result.get("duplicate", False):

        return {
            "current_agent": "calling_agent",
            "next_action": "ignore"
        }

    intent = result.get("intent", "unknown")

    call_status = result.get(
        "call_status",
        "opted_out" if intent == "opt_out" else "failed"
    )

    next_action = result["next_action"]
    message = result.get("message", "")

    customer_message = (
        "[No answer]"
        if no_answer
        else f"Pressed {dtmf_input}"
    )

    conversation = [
        {
            "speaker": "customer",
            "message": customer_message,
            "language": language
        },
        {
            "speaker": "agent",
            "message": message,
            "language": language
        }
    ]

    errors = []

    # Save conversation audit in MongoDB
    try:

        AuditService.save_transcript(
            session_id=session_id,
            visit_id=visit_id,
            speaker="customer",
            message=customer_message,
            language=language,
            event_id=f"{event_id}:customer"
        )

        AuditService.save_transcript(
            session_id=session_id,
            visit_id=visit_id,
            speaker="agent",
            message=message,
            language=language,
            event_id=f"{event_id}:agent"
        )

    except Exception:

        logger.exception("Conversation audit failed")

        errors.append("MongoDB audit write failed")

    requires_human = next_action == "human_review"

    if next_action in ["retry", "retry_later"]:
        workflow_status = "awaiting_input"

    elif next_action == "end_call":
        workflow_status = "completed"

    else:
        workflow_status = "running"

    return {
        "current_agent": "calling_agent",
        "intent": intent,
        "appointment_intent": (
    intent
    if intent in (
        "confirm",
        "cancel",
        "reschedule"
    )
    else state.get(
        "appointment_intent",
        "unknown"
    )
),
        "call_status": call_status,
        "agent_response": message,
        "next_action": next_action,
        "workflow_status": workflow_status,
        "conversation": conversation,
        "requires_human": requires_human,
        "escalation_reason": (
            "Maximum invalid input attempts reached"
            if requires_human
            else ""
        ),
        "do_not_call": intent == "opt_out",
        "attempt_number": (
            attempt_number + 1
            if next_action in ["retry", "retry_later"]
            else attempt_number
        ),
        "errors": errors
    }