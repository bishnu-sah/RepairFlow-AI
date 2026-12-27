import logging
import time

from app.graph.state import AgentState
from app.services.rag_service import RAGService
from app.services.audit_service import AuditService


logger = logging.getLogger(__name__)


def rag_agent(state: AgentState) -> dict:

    start_time = time.perf_counter()

    session_id = state["session_id"]
    visit_id = state["visit_id"]

    event_id = state.get("event_id")

    language = state.get("language", "en")

    query = state.get("rag_query", "").strip()

    appointment_intent = state.get(
        "appointment_intent",
        "unknown"
    )

    errors = []

    # Validate incoming RAG query
    if not query:

        return {
            "current_agent": "rag_agent",
            "rag_answer": "",
            "rag_answer_found": False,
            "rag_source_ids": [],
            "retrieved_context": [],
            "requires_human": True,
            "escalation_reason": "Missing RAG query",
            "escalation_priority": state.get(
                "escalation_priority",
                "normal"
            ),
            "next_action": "human_review",
            "workflow_status": "running",
            "errors": ["Missing RAG query"]
        }

    # Validate event ID
    if not event_id:

        raise ValueError(
            "event_id is required for RAG Agent"
        )

    # Execute RAG pipeline
    try:

        response = RAGService.answer_question(
            query=query,
            language=language
        )

    except Exception:

        logger.exception(
            "RAG Agent execution failed"
        )

        errors.append(
            "RAG Agent execution failed"
        )

        response = RAGService.fallback_response(
            query=query,
            reason="RAG Agent execution failed",
            language=language
        )

    # Convert retrieved documents into dictionaries
    retrieved_context = [
        document.model_dump()
        for document in response.retrieved_documents
    ]

    # Determine whether human assistance is required
    requires_human = (
        state.get("requires_human", False)
        or response.requires_human
        or not response.answer_found
    )

    if requires_human:

        next_action = "human_review"

        workflow_status = "running"

        agent_response = response.answer

        escalation_reason = (
            state.get("escalation_reason")
            or response.escalation_reason
            or "Customer question requires human assistance"
        )

    else:

        next_action = "await_details"

        workflow_status = "awaiting_input"

        escalation_reason = ""

        # Continue collecting missing appointment details
        details = state.get("extracted_details", {})

        missing_fields = [
            field
            for field in (
                "appliance_type",
                "problem_description",
                "landmark",
                "preferred_slot"
            )
            if not details.get(field)
        ]

        if language in ("hi", "mixed"):

            questions = {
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
                    "Aapko kaunsa time slot chahiye?"
                )
            }

            default_question = (
                "Kya hum appointment details continue karein?"
            )

        else:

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
                    "What is your preferred time range?"
                )
            }

            default_question = (
                "Shall we continue with your appointment?"
            )

        follow_up = (
            questions[missing_fields[0]]
            if missing_fields
            else default_question
        )

        agent_response = (
            f"{response.answer} {follow_up}"
        )

    # Calculate execution time
    duration_ms = int(
        (time.perf_counter() - start_time) * 1000
    )

    # MongoDB audit logging
    try:

        AuditService.save_transcript(
            session_id=session_id,
            visit_id=visit_id,
            speaker="agent",
            message=agent_response,
            language=language,
            event_id=f"{event_id}:rag:answer"
        )

        AuditService.save_agent_execution(
            session_id=session_id,
            visit_id=visit_id,
            agent_name="rag_agent",
            status=(
                "escalated"
                if requires_human
                else "completed"
            ),
            duration_ms=duration_ms,
            error=(
                escalation_reason
                if requires_human
                else None
            ),
            event_id=f"{event_id}:rag:execution"
        )

    except Exception:

        logger.exception(
            "RAG audit logging failed"
        )

        errors.append(
            "RAG audit logging failed"
        )

    # Return updated shared state
    return {
        "current_agent": "rag_agent",

        "intent": appointment_intent,

        "appointment_intent": appointment_intent,

        "rag_answer": response.answer,

        "rag_answer_found": response.answer_found,

        "rag_source_ids": response.source_ids,

        "retrieved_context": retrieved_context,

        "requires_human": requires_human,

        "escalation_reason": escalation_reason,

        "escalation_priority": state.get(
            "escalation_priority",
            "normal"
        ),

        "agent_response": agent_response,

        "conversation": [
            {
                "speaker": "agent",
                "message": agent_response,
                "language": language
            }
        ],

        "rag_query": "",

        "customer_input": "",

        "next_action": next_action,

        "workflow_status": workflow_status,

        "errors": errors
    }