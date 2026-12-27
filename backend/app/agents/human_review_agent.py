import logging
import time

from app.graph.state import AgentState

from app.database.postgresql import SessionLocal

from app.repositories.visit_repository import VisitRepository

from app.services.human_review_service import HumanReviewService
from app.services.calling_service import CallingService
from app.services.audit_service import AuditService


logger = logging.getLogger(__name__)


def human_review_agent(state: AgentState) -> dict:

    start_time = time.perf_counter()

    session_id = state["session_id"]
    visit_id = state["visit_id"]
    customer_id = state["customer_id"]

    thread_id = state.get(
        "thread_id",
        session_id
    )

    event_id = state.get("event_id")

    if not event_id:

        raise ValueError(
            "event_id is required for Human Review Agent"
        )

    language = state.get("language", "en")

    urgency = state.get("urgency", "normal")

    do_not_call = state.get("do_not_call", False)

    intent = state.get("intent", "unknown")

    reason = (
        state.get("escalation_reason")
        or "Customer request requires human assistance"
    )

    priority = state.get(
        "escalation_priority",
        "normal"
    )

    errors = []

    task_id = None

    duplicate = False

    # Validate escalation priority
    if priority not in (
        "normal",
        "high",
        "urgent"
    ):

        priority = "normal"

    # Safety issues always receive urgent priority
    if urgency == "urgent":

        priority = "urgent"

    elif (
        state.get("decision") == "failed"
        and priority == "normal"
    ):

        priority = "high"

    try:

        # PostgreSQL transaction
        with SessionLocal.begin() as db:

            visit = VisitRepository.get_by_id(
                db=db,
                visit_id=visit_id
            )

            if visit is None:

                raise ValueError(
                    f"Visit {visit_id} does not exist"
                )

            # Validate customer ownership
            if visit.customer_id != customer_id:

                raise ValueError(
                    "Customer and visit do not match"
                )

            # Persist opt-out even if an urgent case
            # bypassed the Decision Agent.
            if do_not_call or intent == "opt_out":

                CallingService.process_opt_out(
                    db=db,
                    customer_id=customer_id
                )

                do_not_call = True

            # Create persistent human review task
            result = (
                HumanReviewService.create_escalation(
                    db=db,
                    visit_id=visit_id,
                    thread_id=thread_id,
                    reason=reason,
                    priority=priority
                )
            )

            task_id = result["task_id"]

            duplicate = result.get(
                "duplicate",
                False
            )

            priority = result.get(
                "priority",
                priority
            )

        # SQL transaction completed successfully

        next_action = "await_human_review"

        workflow_status = "awaiting_human"

        if priority == "urgent":

            if language in ("hi", "mixed"):

                message = (
                    "Appliance ka use turant band karein. "
                    "Agar dhuaan ya aag hai, surakshit jagah "
                    "par jaayein aur emergency services "
                    "se sampark karein. "
                    "Aapka case urgent human review ke "
                    "liye register kar diya gaya hai."
                )

            else:

                message = (
                    "Please stop using the appliance. "
                    "If there is smoke or fire, move to "
                    "safety and contact emergency services. "
                    "Your case has been registered for "
                    "urgent human review."
                )

        else:

            if language in ("hi", "mixed"):

                message = (
                    "Aapka request hamari support team "
                    "ke review ke liye register "
                    "kar diya gaya hai."
                )

            else:

                message = (
                    "Your request has been registered "
                    "for review by our support team."
                )

    except Exception:

        logger.exception(
            "Human review task creation failed"
        )

        errors.append(
            "Human review task creation failed"
        )

        task_id = None

        next_action = "end_call"

        workflow_status = "failed"

        do_not_call = state.get(
            "do_not_call",
            False
        )

        if priority == "urgent":

            message = (
                "Stop using the appliance. "
                "If there is smoke or fire, move to "
                "safety and contact emergency services. "
                "We could not register your request. "
                "Please contact human support directly."
            )

        else:

            message = (
                "We could not register your request "
                "at this time. Please contact "
                "our support team directly."
            )

    duration_ms = int(
        (time.perf_counter() - start_time) * 1000
    )

    # MongoDB audit logging
    try:

        # Only log a pending escalation when the
        # PostgreSQL task was successfully created.
        if task_id is not None and not duplicate:

            AuditService.save_escalation(
                session_id=session_id,
                visit_id=visit_id,
                reason=reason,
                priority=priority,
                event_id=f"human-task:{task_id}"
            )

        AuditService.save_transcript(
            session_id=session_id,
            visit_id=visit_id,
            speaker="agent",
            message=message,
            language=language,
            event_id=f"{event_id}:human:response"
        )

        AuditService.save_agent_execution(
            session_id=session_id,
            visit_id=visit_id,
            agent_name="human_review_agent",
            status=(
                "failed"
                if task_id is None
                else "awaiting_human"
            ),
            duration_ms=duration_ms,
            error=(
                "Escalation creation failed"
                if task_id is None
                else None
            ),
            event_id=f"{event_id}:human:execution"
        )

    except Exception:

        logger.exception(
            "Human review audit logging failed"
        )

        errors.append(
            "Human review audit logging failed"
        )

    return {
        "current_agent": "human_review_agent",

        "requires_human": True,

        "human_task_id": task_id,

        "human_resolution": None,

        "escalation_reason": reason,

        "escalation_priority": priority,

        "do_not_call": do_not_call,

        "agent_response": message,

        "conversation": [
            {
                "speaker": "agent",
                "message": message,
                "language": language
            }
        ],

        "customer_input": "",

        "next_action": next_action,

        "workflow_status": workflow_status,

        "errors": errors
    }