import logging
import time

from datetime import date

from app.graph.state import AgentState
from app.database.postgresql import SessionLocal

from app.repositories.visit_repository import VisitRepository

from app.services.calling_service import CallingService
from app.services.scheduling_service import SchedulingService
from app.services.waiting_list_service import WaitingListService
from app.services.audit_service import AuditService


logger = logging.getLogger(__name__)


def normalize_appliance(value: str | None) -> str:

    if not value:
        return ""

    normalized = " ".join(
        value.strip().lower().split()
    )

    aliases = {
        "ac": "ac",
        "a/c": "ac",
        "air conditioner": "ac",
        "air conditioning": "ac",
        "fridge": "refrigerator",
        "refrigerator": "refrigerator",
        "washing machine": "washing machine",
        "washer": "washing machine"
    }

    return aliases.get(normalized, normalized)


def prioritize_slots(
    slots: list[dict],
    preferred_slot: str | None
) -> list[dict]:

    if not preferred_slot:
        return slots

    return sorted(
        slots,
        key=lambda slot: (
            f"{slot['start_time']}-{slot['end_time']}"
            != preferred_slot
        )
    )


def decision_agent(state: AgentState) -> dict:

    start_time = time.perf_counter()

    session_id = state["session_id"]
    visit_id = state["visit_id"]
    customer_id = state["customer_id"]

    event_id = state.get("event_id")

    if not event_id:
        raise ValueError("event_id is required")

    language = state.get("language", "en")

    intent = state.get("intent", "unknown")

    appointment_intent = state.get(
        "appointment_intent",
        "unknown"
    )

    details = state.get("extracted_details", {})

    urgency = state.get("urgency", "normal")

    do_not_call = state.get("do_not_call", False)

    requires_human = state.get("requires_human", False)

    escalation_reason = state.get(
        "escalation_reason", ""
    )

    escalation_priority = state.get(
        "escalation_priority", "normal"
    )

    decision = "unknown"
    decision_reason = ""
    decision_result = {}

    released_slot_id = None
    available_slots = []
    waiting_candidate = None

    next_action = "end_call"
    workflow_status = "completed"

    message = ""
    errors = []

    appliance_conflict = False

    try:

        with SessionLocal.begin() as db:

            # Verify visit ownership

            visit = VisitRepository.get_by_id(
                db,
                visit_id
            )

            if visit is None:

                raise ValueError(
                    f"Visit {visit_id} does not exist"
                )

            if visit.customer_id != customer_id:

                raise ValueError(
                    "Customer and visit do not match"
                )

            # Persist communication preferences

            if do_not_call or intent == "opt_out":

                decision_result = (
                    CallingService.process_opt_out(
                        db=db,
                        customer_id=customer_id
                    )
                )

                do_not_call = True

            # Validate appointment consistency

            if (
                intent in ("confirm", "reschedule")
                and urgency != "urgent"
                and not do_not_call
                and not requires_human
            ):

                visit = SchedulingService.lock_visit(
                    db,
                    visit_id
                )

                booked_appliance = normalize_appliance(
                    visit.appliance_type
                )

                requested_appliance = normalize_appliance(
                    details.get("appliance_type")
                )

                if (
                    requested_appliance
                    and requested_appliance != booked_appliance
                ):

                    appliance_conflict = True

                    requires_human = True

                    escalation_priority = "normal"

                    escalation_reason = (
                        f"Booked appliance is "
                        f"{visit.appliance_type}, "
                        f"but customer reported "
                        f"{details.get('appliance_type')}"
                    )

                elif intent == "confirm":

                    reservation = (
                        SchedulingService
                        .get_existing_reservation(
                            db=db,
                            visit_id=visit_id
                        )
                    )

                    preferred_slot = (
                        details.get("preferred_slot")
                        or visit.preferred_slot
                    )

                    preferred_date = details.get(
                        "preferred_date"
                    )

                    date_changed = (
                        bool(preferred_date)
                        and str(preferred_date)
                        != reservation["visit_date"]
                    )

                    time_changed = (
                        bool(preferred_slot)
                        and preferred_slot
                        != reservation["time_slot"]
                    )

                    if date_changed or time_changed:

                        intent = "reschedule"

                        appointment_intent = "reschedule"

            # PRIORITY 1: Urgent safety issue

            if urgency == "urgent":

                decision = "escalate"

                decision_reason = (
                    "Potential appliance safety hazard"
                )

                requires_human = True

                escalation_priority = "urgent"

                escalation_reason = decision_reason

                next_action = "human_review"

                workflow_status = "running"

                message = (
                    "Please stop using the appliance. "
                    "If there is smoke or fire, move to "
                    "safety and contact emergency services. "
                    "Urgent human assistance is required."
                )

            # PRIORITY 2: Customer opt-out

            elif do_not_call:

                decision = "opt_out"

                decision_reason = (
                    "Customer requested no further calls"
                )

                message = (
                    "Your communication preference "
                    "has been updated. You will not "
                    "receive further automated calls."
                )

            # PRIORITY 3: Existing escalation

            elif requires_human:

                decision = "escalate"

                decision_reason = (
                    escalation_reason
                    or "Human assistance is required"
                )

                escalation_reason = decision_reason

                next_action = "human_review"

                workflow_status = "running"

                if appliance_conflict:

                    message = (
                        "The appliance you reported does "
                        "not match your existing booking. "
                        "Our support team will help clarify "
                        "your request."
                    )

                else:

                    message = (
                        "Our support team will assist you."
                    )

            # PRIORITY 4: Confirm appointment

            elif intent == "confirm":

                VisitRepository.update_details(
                    db=db,
                    visit_id=visit_id,

                    problem_description=(
                        details.get("problem_description")
                        or visit.problem_description
                    ),

                    preferred_slot=(
                        details.get("preferred_slot")
                        or visit.preferred_slot
                    ),

                    urgency=urgency
                )

                decision_result = (
                    SchedulingService.confirm_visit(
                        db=db,
                        visit_id=visit_id
                    )
                )

                decision = "confirm"

                decision_reason = decision_result["reason"]

                appointment_intent = "confirm"

                message = (
                    "Your existing appointment "
                    "has been confirmed."
                )

            # PRIORITY 5: Cancel appointment

            elif intent == "cancel":

                decision_result = (
                    SchedulingService.cancel_visit(
                        db=db,
                        visit_id=visit_id
                    )
                )

                decision = "cancel"

                appointment_intent = "cancel"

                decision_reason = decision_result["reason"]

                released_slot_id = decision_result.get(
                    "released_slot_id"
                )

                if released_slot_id is not None:

                    waiting_candidate = (
                        WaitingListService.get_next_candidate(
                            db=db,
                            slot_id=released_slot_id
                        )
                    )

                message = (
                    "Your appointment has been cancelled."
                )

            # PRIORITY 6: Reschedule appointment

            elif intent == "reschedule":

                appointment_intent = "reschedule"

                requested_slot_id = state.get(
                    "requested_slot_id"
                )

                preferred_date = details.get(
                    "preferred_date"
                )

                preferred_slot = details.get(
                    "preferred_slot"
                )

                target_date = (
                    date.fromisoformat(
                        str(preferred_date)
                    )
                    if preferred_date
                    else visit.visit_date
                )

                # Offer available slots

                if requested_slot_id is None:

                    available_slots = (
                        SchedulingService.get_available_slots(
                            db=db,
                            appliance_type=visit.appliance_type,
                            visit_date=target_date
                        )
                    )

                    available_slots = prioritize_slots(
                        available_slots,
                        preferred_slot
                    )

                    decision = "offer_slots"

                    decision_reason = (
                        "Customer requested rescheduling "
                        "and must select an available slot"
                    )

                    if available_slots:

                        next_action = "await_slot_selection"

                        workflow_status = "awaiting_input"

                        options = []

                        for index, slot in enumerate(
                            available_slots,
                            start=1
                        ):

                            options.append(
                                f"Option {index}: "
                                f"{slot['start_time']} to "
                                f"{slot['end_time']}"
                            )

                        preferred_available = any(
                            (
                                f"{slot['start_time']}-"
                                f"{slot['end_time']}"
                            ) == preferred_slot

                            for slot in available_slots
                        )

                        if (
                            preferred_slot
                            and not preferred_available
                        ):

                            message = (
                                "Your preferred time is not "
                                "available. Alternative slots: "
                                + "; ".join(options)
                                + ". Please select an option."
                            )

                        else:

                            message = (
                                "Available appointment slots: "
                                + "; ".join(options)
                                + ". Please select an option."
                            )

                    else:

                        requires_human = True

                        escalation_reason = (
                            "No available slots on requested date"
                        )

                        next_action = "human_review"

                        workflow_status = "running"

                        message = (
                            "No suitable slots are available. "
                            "Our support team can assist you."
                        )

                # Process selected slot

                else:

                    decision_result = (
                        SchedulingService.reschedule_visit(
                            db=db,
                            visit_id=visit_id,
                            new_slot_id=requested_slot_id
                        )
                    )

                    result_status = decision_result.get(
                        "status"
                    )

                    if result_status == "slot_unavailable":

                        decision = "offer_alternatives"

                        decision_reason = (
                            "Requested slot is unavailable"
                        )

                        available_slots = (
                            decision_result.get(
                                "alternatives", []
                            )
                        )

                        available_slots = prioritize_slots(
                            available_slots,
                            preferred_slot
                        )

                        if available_slots:

                            next_action = "await_slot_selection"

                            workflow_status = "awaiting_input"

                            message = (
                                "Your requested slot is full. "
                                "Please select another "
                                "available slot."
                            )

                        else:

                            requires_human = True

                            escalation_reason = (
                                "No alternative slots available"
                            )

                            next_action = "human_review"

                            workflow_status = "running"

                            message = (
                                "No alternative slots are "
                                "available. Human assistance "
                                "is required."
                            )

                    elif result_status == "scheduled":

                        decision = "reschedule"

                        decision_reason = decision_result[
                            "reason"
                        ]

                        old_slot_id = decision_result.get(
                            "old_slot_id"
                        )

                        new_slot_id = decision_result.get(
                            "new_slot_id"
                        )

                        # Persist problem details while
                        # preserving the actual allocated slot.

                        if new_slot_id is not None:

                            VisitRepository.update_details(
                                db=db,
                                visit_id=visit_id,

                                problem_description=(
                                    details.get(
                                        "problem_description"
                                    )
                                    or visit.problem_description
                                ),

                                preferred_slot=(
                                    visit.preferred_slot
                                ),

                                urgency=urgency
                            )

                        if (
                            old_slot_id is not None
                            and old_slot_id != new_slot_id
                        ):

                            released_slot_id = old_slot_id

                            waiting_candidate = (
                                WaitingListService
                                .get_next_candidate(
                                    db=db,
                                    slot_id=released_slot_id
                                )
                            )

                        if new_slot_id is None:

                            message = (
                                "Your existing appointment "
                                "remains scheduled."
                            )

                        else:

                            message = (
                                "Your appointment has been "
                                "rescheduled successfully."
                            )

                    else:

                        decision = "escalate"

                        requires_human = True

                        decision_reason = (
                            "Appointment requires further "
                            "scheduling verification"
                        )

                        escalation_reason = decision_reason

                        next_action = "human_review"

                        workflow_status = "running"

                        message = (
                            "Our support team will help "
                            "verify your appointment."
                        )

            # PRIORITY 7: Unknown intention

            else:

                decision = "escalate"

                decision_reason = (
                    "Customer intention remains unclear"
                )

                requires_human = True

                escalation_reason = decision_reason

                next_action = "human_review"

                workflow_status = "running"

                message = (
                    "Our support team will help "
                    "clarify your request."
                )

    # Transaction failure handling

    except Exception:

        logger.exception(
            "Decision Agent transaction failed"
        )

        errors.append(
            "Decision Agent transaction failed"
        )

        decision = "failed"

        decision_reason = (
            "Unable to complete scheduling operation"
        )

        decision_result = {}

        released_slot_id = None

        available_slots = []

        waiting_candidate = None

        do_not_call = state.get(
            "do_not_call", False
        )

        requires_human = True

        escalation_reason = decision_reason

        next_action = "human_review"

        workflow_status = "running"

        message = (
            "We could not complete your request. "
            "Our support team will assist you."
        )

    duration_ms = int(
        (
            time.perf_counter()
            - start_time
        ) * 1000
    )

    # MongoDB audit logging

    try:

        AuditService.save_decision(
            session_id=session_id,
            visit_id=visit_id,
            decision=decision,
            reason=decision_reason,

            result={
                **decision_result,
                "released_slot_id": released_slot_id,
                "waiting_candidate": waiting_candidate,
                "intent": intent,
                "appointment_intent": appointment_intent
            },

            event_id=f"{event_id}:decision"
        )

        AuditService.save_transcript(
            session_id=session_id,
            visit_id=visit_id,
            speaker="agent",
            message=message,
            language=language,
            event_id=f"{event_id}:decision:response"
        )

        AuditService.save_agent_execution(
            session_id=session_id,
            visit_id=visit_id,
            agent_name="decision_agent",

            status=(
                "failed"
                if decision == "failed"
                else "escalated"
                if requires_human
                else "completed"
            ),

            duration_ms=duration_ms,

            error=(
                decision_reason
                if decision == "failed"
                else None
            ),

            event_id=f"{event_id}:decision:execution"
        )

    except Exception:

        logger.exception(
            "Decision Agent audit failed"
        )

        errors.append(
            "Decision Agent audit failed"
        )

    # Return updated LangGraph state

    return {
        "current_agent": "decision_agent",

        "intent": intent,

        "appointment_intent": (
            intent
            if intent in (
                "confirm",
                "cancel",
                "reschedule"
            )
            else appointment_intent
        ),

        "decision": decision,

        "decision_reason": decision_reason,

        "decision_result": decision_result,

        "released_slot_id": released_slot_id,

        "available_slots": available_slots,

        "waiting_candidate": waiting_candidate,

        "requires_human": requires_human,

        "escalation_reason": escalation_reason,

        "escalation_priority": escalation_priority,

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

        "requested_slot_id": None,

        "next_action": next_action,

        "workflow_status": workflow_status,

        "errors": errors
    }