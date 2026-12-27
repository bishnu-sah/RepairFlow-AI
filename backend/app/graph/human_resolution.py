import logging
import time

from pydantic import ValidationError

from app.graph.state import AgentState

from app.database.postgresql import SessionLocal

from app.schemas.human_resolution_schema import (
    HumanResolution
)

from app.services.human_resolution_service import (
    HumanResolutionService
)

from app.services.audit_service import AuditService


logger = logging.getLogger(__name__)


def human_resolution_node(state: AgentState) -> dict:

    start_time = time.perf_counter()

    session_id = state["session_id"]
    visit_id = state["visit_id"]
    customer_id = state["customer_id"]
    thread_id = state["thread_id"]

    task_id = state.get("human_task_id")

    raw_resolution = state.get("human_resolution")

    language = state.get("language", "en")

    errors = []

    result = {}

    requires_human = True

    next_action = "end_call"

    workflow_status = "resolution_failed"

    decision = "human_resolution_failed"

    decision_reason = ""

    message = (
        "The support team's decision could not "
        "be processed."
    )

    try:

        # Validate task ID
        if task_id is None:

            raise ValueError(
                "Human review task ID is required"
            )

        # Validate human response
        resolution = HumanResolution.model_validate(
            raw_resolution
        )

        # Execute business operations
        # Commit on success, rollback on failure
        with SessionLocal.begin() as db:

            result = (
                HumanResolutionService.process_resolution(
                    db=db,
                    task_id=task_id,
                    visit_id=visit_id,
                    customer_id=customer_id,
                    thread_id=thread_id,
                    resolution=resolution
                )
            )

        status = result["status"]

        decision = resolution.action

        decision_reason = resolution.notes

        # Completed operator action
        if status == "resolved":

            requires_human = False

            workflow_status = "completed"

            messages = {
                "cancel_visit": (
                    "Your appointment has been cancelled "
                    "by our support team."
                ),

                "reschedule_visit": (
                    "Your appointment has been rescheduled "
                    "by our support team."
                ),

                "resolve_query": (
                    "Our support team has recorded "
                    "an answer to your query."
                )
            }

            message = messages.get(
                resolution.action,
                "Your request has been reviewed."
            )

        # Duplicate resolution
        elif status == "already_resolved":

            requires_human = False

            workflow_status = "completed"

            decision = "already_resolved"

            decision_reason = (
                "Human review task was already resolved"
            )

            message = (
                "This review task has already "
                "been processed."
            )

        # Manual action still required
        elif status == "in_review":

            requires_human = True

            workflow_status = "awaiting_manual_action"

            if resolution.action == "assign_safety_support":

                message = (
                    "Your case requires urgent safety "
                    "assistance. The support task remains open."
                )

            else:

                message = (
                    "Your request remains open for "
                    "manual support follow-up."
                )

        else:

            raise ValueError(
                f"Unsupported resolution status: {status}"
            )

    except ValidationError:

        logger.exception(
            "Human resolution validation failed"
        )

        errors.append(
            "Invalid human resolution"
        )

        decision_reason = (
            "Operator response failed schema validation"
        )

    except ValueError as exc:

        logger.warning(
            "Human resolution rejected: %s",
            exc
        )

        errors.append(str(exc))

        decision_reason = str(exc)

    except Exception:

        logger.exception(
            "Human resolution processing failed"
        )

        errors.append(
            "Human resolution processing failed"
        )

        decision_reason = (
            "Unable to complete the database operation"
        )

    # Calculate execution duration
    duration_ms = int(
        (time.perf_counter() - start_time) * 1000
    )

    # Save MongoDB audit records
    try:

        AuditService.save_decision(
            session_id=session_id,
            visit_id=visit_id,
            decision=decision,
            reason=decision_reason,
            result=result
        )

        AuditService.save_agent_execution(
            session_id=session_id,
            visit_id=visit_id,
            agent_name="human_resolution",
            status=workflow_status,
            duration_ms=duration_ms,
            error=(
                "; ".join(errors)
                if errors
                else None
            )
        )

    except Exception:

        logger.exception(
            "Human resolution audit failed"
        )

        errors.append(
            "MongoDB audit write failed"
        )

    return {
        "current_agent": "human_resolution",

        "decision": decision,

        "decision_reason": decision_reason,

        "decision_result": result,

        "requires_human": requires_human,

        "agent_response": message,

        "next_action": next_action,

        "workflow_status": workflow_status,

        "conversation": [
            {
                "speaker": "agent",
                "message": message,
                "language": language
            }
        ],

        "errors": errors
    }