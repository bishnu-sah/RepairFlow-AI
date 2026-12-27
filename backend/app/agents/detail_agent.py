import logging
import re

from app.graph.state import AgentState
from app.services.extraction_service import ExtractionService
from app.services.audit_service import AuditService


logger = logging.getLogger(__name__)

MAX_CLARIFICATIONS = 3

SAFETY_PATTERN = re.compile(
    r"burning smell|smoke|sparks?|electric shock|"
    r"jalne ki (?:smell|badbu)|dhua[nm]?|"
    r"जलने की बदबू|धुआँ|करंट",
    re.IGNORECASE
)

OPT_OUT_PATTERN = re.compile(
    r"do not call me again|don't call me again|"
    r"never call me again|call mat karna|"
    r"फोन मत करना",
    re.IGNORECASE
)


def detail_agent(state: AgentState) -> dict:

    session_id = state["session_id"]
    visit_id = state["visit_id"]

    language = state.get("language", "en")

    customer_input = state.get(
        "customer_input", ""
    ).strip()

    current_intent = state.get("intent", "unknown")

    # Preserve original appointment intent
    appointment_intent = state.get(
        "appointment_intent",
        "unknown"
    )

    if appointment_intent == "unknown":

        if current_intent in (
            "confirm",
            "cancel",
            "reschedule"
        ):

            appointment_intent = current_intent

    # Restore appointment intent after RAG
    if current_intent == "question":

        current_intent = appointment_intent

    clarification_count = state.get(
        "clarification_count", 0
    )

    # Ask initial questions
    if not customer_input:

        message = (
            "Please describe your appliance problem, "
            "nearby landmark and preferred time slot."
        )

        if language in ("hi", "mixed"):

            message = (
                "Kripya appliance ki problem, "
                "nearby landmark aur preferred "
                "time slot batayein."
            )

        return {
            "current_agent": "detail_agent",
            "appointment_intent": appointment_intent,
            "agent_response": message,
            "rag_query": "",
            "next_action": "await_details",
            "workflow_status": "awaiting_input",
            "conversation": [
                {
                    "speaker": "agent",
                    "message": message,
                    "language": language
                }
            ]
        }

    event_id = state.get("event_id")

    if not event_id:

        raise ValueError("event_id is required")

    errors = []

    # Preserve previously extracted information
    details = dict(
        state.get("extracted_details", {})
    )

    # Deterministic safety and opt-out checks
    safety_detected = bool(
        SAFETY_PATTERN.search(customer_input)
    )

    opt_out_detected = bool(
        OPT_OUT_PATTERN.search(customer_input)
    )

    requires_human = False
    escalation_reason = ""
    escalation_priority = "normal"

    urgency = state.get("urgency", "normal")

    # Reset previous RAG query
    rag_query = ""

    intent = current_intent

    do_not_call = state.get("do_not_call", False)

    previous_missing_fields = [
        field
        for field in (
            "appliance_type",
            "problem_description",
            "landmark",
            "preferred_slot"
        )
        if not details.get(field)
    ]

    try:

        # IMPORTANT FIX:
        # Extract only the latest customer message.
        # Previous details are already stored in state.
        # Do not resend previously answered FAQ questions.

        extracted = ExtractionService.extract_details(
            customer_input=customer_input,
            current_intent=current_intent
        )

        data = extracted.model_dump()

        intent = data["intent"]

        if intent == "unknown":

            intent = current_intent

        language = (
            data["language"]
            if data["language"] != "unknown"
            else language
        )

        # Preserve urgent safety state
        if urgency != "urgent":

            urgency = data["urgency"]

        requires_human = data["requires_human"]

        escalation_reason = (
            data.get("escalation_reason") or ""
        )

        do_not_call = (
            do_not_call or data["do_not_call"]
        )

        # RAG query must originate from the current turn
        rag_query = (
            data.get("customer_question") or ""
        ).strip()

        # Restore appointment intent if no FAQ was found
        if intent == "question" and not rag_query:

            intent = appointment_intent

        # Merge new details with previous details
        detail_fields = [
            "appliance_type",
            "problem_description",
            "landmark",
            "preferred_date",
            "preferred_slot"
        ]

        for field in detail_fields:

            if data.get(field) is not None:

                details[field] = data[field]

        # Clear old slot only when the latest response
        # explicitly expresses an unclear time preference.
        unclear_time_pattern = re.compile(
            r"after lunch|sometime|anytime|maybe|"
            r"not sure|after noon|"
            r"kabhi bhi|pata nahi|"
            r"दोपहर के बाद",
            re.IGNORECASE
        )

        if (
            "preferred_slot" in data["missing_fields"]
            and data.get("preferred_slot") is None
            and unclear_time_pattern.search(customer_input)
        ):

            details["preferred_slot"] = None

    except Exception:

        logger.exception("Customer extraction failed")

        errors.append("LLM extraction failed")

        requires_human = True

        escalation_reason = (
            "Unable to understand customer response"
        )

    # Safety and opt-out override LLM output
    if safety_detected or urgency == "urgent":

        urgency = "urgent"

        requires_human = True

        escalation_priority = "urgent"

        escalation_reason = (
            "Potential appliance safety hazard"
        )

    if opt_out_detected:

        do_not_call = True

    if do_not_call:

        intent = "opt_out"

    details["urgency"] = urgency

    # Validate required appointment details
    required_fields = [
        "appliance_type",
        "problem_description",
        "landmark",
        "preferred_slot"
    ]

    missing_fields = [
        field
        for field in required_fields
        if not details.get(field)
    ]

    details["missing_fields"] = missing_fields

    details_complete = not missing_fields

    # Priority-based routing
    if urgency == "urgent":

        next_action = "human_review"

        message = (
            "This may be a safety hazard. "
            "Stop using the appliance. "
            "If there is smoke or fire, move to safety "
            "and contact emergency services. "
            "We will flag this for urgent human assistance."
        )

    elif do_not_call:

        next_action = "decision_agent"

        message = (
            "Understood. We will process your "
            "request not to receive further calls."
        )

    elif requires_human:

        next_action = "human_review"

        message = (
            "I will refer this case to our support team."
        )

    elif intent == "cancel":

        next_action = "decision_agent"

        message = (
            "Understood. I will process your "
            "cancellation request."
        )

    elif rag_query:

        next_action = "rag_agent"

        message = (
            "Let me check that information for you."
        )

    elif intent not in ["confirm", "reschedule"]:

        next_action = "human_review"

        requires_human = True

        escalation_reason = (
            "Customer intent remains unclear"
        )

        message = (
            "I will refer your request to our support team."
        )

    elif missing_fields:

        # Reset clarification count when the customer
        # successfully provides additional details.
        if len(missing_fields) < len(previous_missing_fields):

            clarification_count = 0

        else:

            clarification_count += 1

        if clarification_count >= MAX_CLARIFICATIONS:

            next_action = "human_review"

            requires_human = True

            escalation_reason = (
                "Required appointment details remain unclear"
            )

            message = (
                "Our support team will help clarify "
                "your appointment details."
            )

        else:

            next_action = "await_details"

            questions = {
                "appliance_type": (
                    "Which appliance needs repair?"
                ),
                "problem_description": (
                    "What problem are you experiencing?"
                ),
                "landmark": (
                    "What is your nearby landmark?"
                ),
                "preferred_slot": (
                    "Could you specify a preferred time range?"
                )
            }

            hindi_questions = {
                "appliance_type": (
                    "Kaunsa appliance repair karwana hai?"
                ),
                "problem_description": (
                    "Appliance mein kya problem aa rahi hai?"
                ),
                "landmark": (
                    "Aapka nearby landmark kya hai?"
                ),
                "preferred_slot": (
                    "Kripya apna preferred time range batayein."
                )
            }

            if language in ("hi", "mixed"):

                message = hindi_questions[
                    missing_fields[0]
                ]

            else:

                message = questions[
                    missing_fields[0]
                ]

    else:

        next_action = "decision_agent"

        clarification_count = 0

        message = (
            "Thank you. I have collected your details. "
            "Let me check your appointment."
        )

    # Update appointment intent only when the customer
    # expresses an appointment-related intention.
    if intent in (
        "confirm",
        "cancel",
        "reschedule"
    ):

        appointment_intent = intent

    # Prepare conversation messages
    conversation = [
        {
            "speaker": "customer",
            "message": customer_input,
            "language": language
        },
        {
            "speaker": "agent",
            "message": message,
            "language": language
        }
    ]

    # Save MongoDB audit documents
    try:

        AuditService.save_transcript(
            session_id=session_id,
            visit_id=visit_id,
            speaker="customer",
            message=customer_input,
            language=language,
            event_id=f"{event_id}:detail:customer"
        )

        AuditService.save_transcript(
            session_id=session_id,
            visit_id=visit_id,
            speaker="agent",
            message=message,
            language=language,
            event_id=f"{event_id}:detail:agent"
        )

        AuditService.save_extracted_details(
            session_id=session_id,
            visit_id=visit_id,
            extracted_data={
                **details,
                "intent": intent,
                "appointment_intent": appointment_intent,
                "requires_human": requires_human,
                "do_not_call": do_not_call
            },
            event_id=f"{event_id}:extraction"
        )

    except Exception:

        logger.exception("Detail agent audit failed")

        errors.append("MongoDB audit write failed")

    # Return updated shared agent state
    return {
        "current_agent": "detail_agent",

        "intent": intent,

        "appointment_intent": appointment_intent,

        "language": language,

        "extracted_details": details,

        "details_complete": details_complete,

        "clarification_count": clarification_count,

        "requires_human": requires_human,

        "escalation_reason": escalation_reason,

        "escalation_priority": escalation_priority,

        "urgency": urgency,

        "do_not_call": do_not_call,

        "rag_query": rag_query,

        "agent_response": message,

        "conversation": conversation,

        "customer_input": "",

        "next_action": next_action,

        "workflow_status": (
            "awaiting_input"
            if next_action == "await_details"
            else "running"
        ),

        "errors": errors
    }