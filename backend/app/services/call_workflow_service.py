import hashlib
import json

from datetime import datetime, timedelta
from threading import RLock
from uuid import uuid5, NAMESPACE_URL
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.graph.state import create_initial_state
from app.repositories.visit_repository import VisitRepository
from app.repositories.customer_repository import CustomerRepository

from app.schemas.call_schema import (
    StartCallRequest,
    CallRespondRequest,
    CallStateResponse
)


workflow_lock = RLock()


class WorkflowError(Exception):

    def __init__(
        self,
        message: str,
        status_code: int = 400
    ):
        super().__init__(message)
        self.status_code = status_code


class CallWorkflowService:

    ALLOWED_RESPONSES = {
        "await_response": {"dtmf", "no_answer"},
        "retry": {"dtmf", "no_answer"},
        "retry_later": {"dtmf", "no_answer"},
        "await_details": {"text"},
        "await_slot_selection": {"slot_selection"}
    }

    # =====================================
    # GENERATE SESSION ID
    # =====================================

    @staticmethod
    def generate_session_id(visit_id: int) -> str:

        return str(
            uuid5(
                NAMESPACE_URL,
                f"repairflow:visit:{visit_id}"
            )
        )

    # =====================================
    # GRAPH CONFIGURATION
    # =====================================

    @staticmethod
    def get_config(session_id: str) -> dict:

        return {
            "configurable": {
                "thread_id": session_id
            },
            "recursion_limit": 25
        }

    # =====================================
    # SERIALIZE STATE
    # =====================================

    @staticmethod
    def serialize_state(state: dict) -> CallStateResponse:

        normalized_state = dict(state)

        normalized_state["extracted_details"] = (
            state.get("extracted_details") or {}
        )

        normalized_state["decision_result"] = (
            state.get("decision_result") or {}
        )

        normalized_state["available_slots"] = (
            state.get("available_slots") or []
        )

        normalized_state["conversation"] = (
            state.get("conversation") or []
        )

        return CallStateResponse.model_validate(
            normalized_state
        )

    # =====================================
    # RETRIEVE EXISTING SESSION
    # =====================================

    @classmethod
    def get_session(
        cls,
        graph,
        session_id: str
    ) -> CallStateResponse:

        config = cls.get_config(session_id)

        with workflow_lock:

            snapshot = graph.get_state(config)

            if not snapshot.values:

                raise WorkflowError(
                    "Call session not found",
                    status_code=404
                )

            return cls.serialize_state(
                snapshot.values
            )

    # =====================================
    # START CALL SESSION
    # =====================================

    @classmethod
    def start_call(
        cls,
        graph,
        db: Session,
        request: StartCallRequest
    ) -> CallStateResponse:

        with workflow_lock:

            visit = VisitRepository.get_by_id(
                db,
                request.visit_id
            )

            if visit is None:

                raise WorkflowError(
                    "Visit not found",
                    status_code=404
                )

            customer = CustomerRepository.get_by_id(
                db,
                visit.customer_id
            )

            if customer is None:

                raise WorkflowError(
                    "Customer not found",
                    status_code=404
                )

            if customer.do_not_call:

                raise WorkflowError(
                    "Customer has opted out of calls",
                    status_code=409
                )

            session_id = cls.generate_session_id(
                visit.id
            )

            config = cls.get_config(session_id)

            existing = graph.get_state(config)

            if existing.values:

                return cls.serialize_state(
                    existing.values
                )

            if visit.status != "booked":

                raise WorkflowError(
                    "Only booked visits can start calls",
                    status_code=409
                )

            tomorrow = (
                datetime.now(
                    ZoneInfo("Asia/Kolkata")
                ).date()
                + timedelta(days=1)
            )

            if visit.visit_date != tomorrow:

                raise WorkflowError(
                    "Only tomorrow's visits are eligible",
                    status_code=409
                )

            language = (
                request.language
                or customer.preferred_language
            )

            state = create_initial_state(
                session_id=session_id,
                visit_id=visit.id,
                customer_id=customer.id,
                customer_name=customer.name,
                phone=customer.phone,
                language=language
            )

            state["event_id"] = (
                f"{session_id}:start"
            )

            state["event_fingerprint"] = ""

            result = graph.invoke(
                state,
                config=config
            )

            return cls.serialize_state(result)

    # =====================================
    # GENERATE SHA-256 FINGERPRINT
    # =====================================

    @staticmethod
    def generate_event_fingerprint(
        request: CallRespondRequest
    ) -> str:

        payload = request.model_dump(
            mode="json",
            exclude={"event_id"}
        )

        canonical_payload = json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False
        )

        return hashlib.sha256(
            canonical_payload.encode("utf-8")
        ).hexdigest()

    # =====================================
    # DUPLICATE EVENT DETECTION
    # =====================================

    @staticmethod
    def is_duplicate_event(
        graph,
        config: dict,
        event_id: str
    ) -> bool:

        for snapshot in graph.get_state_history(
            config
        ):

            if snapshot.values.get(
                "event_id"
            ) == event_id:

                return True

        return False

    # =====================================
    # ADVANCED DUPLICATE EVENT VALIDATION
    # =====================================

    @classmethod
    def validate_event_replay(
        cls,
        graph,
        config: dict,
        request: CallRespondRequest
    ) -> bool:

        incoming_fingerprint = (
            cls.generate_event_fingerprint(request)
        )

        for snapshot in graph.get_state_history(
            config
        ):

            previous_state = snapshot.values

            if previous_state.get(
                "event_id"
            ) != request.event_id:

                continue

            stored_fingerprint = (
                previous_state.get(
                    "event_fingerprint"
                )
            )

            # Protect older checkpoints

            if not stored_fingerprint:

                raise WorkflowError(
                    "Existing event payload cannot be verified",
                    status_code=409
                )

            # Reject conflicting payloads

            if stored_fingerprint != incoming_fingerprint:

                raise WorkflowError(
                    "Event ID already used with a different payload",
                    status_code=409
                )

            return True

        return False

    # =====================================
    # VALIDATE WORKFLOW TRANSITION
    # =====================================

    @classmethod
    def validate_transition(
        cls,
        state: dict,
        response_type: str
    ) -> None:

        next_action = state.get("next_action")

        allowed = cls.ALLOWED_RESPONSES.get(
            next_action,
            set()
        )

        if response_type not in allowed:

            raise WorkflowError(
                (
                    f"Response type '{response_type}' "
                    f"is not allowed during "
                    f"'{next_action}'"
                ),
                status_code=409
            )

    # =====================================
    # PROCESS CUSTOMER RESPONSE
    # =====================================

    @classmethod
    def respond(
        cls,
        graph,
        session_id: str,
        request: CallRespondRequest
    ) -> CallStateResponse:

        config = cls.get_config(session_id)

        with workflow_lock:

            snapshot = graph.get_state(config)

            if not snapshot.values:

                raise WorkflowError(
                    "Call session not found",
                    status_code=404
                )

            state = snapshot.values

            # Protect pending graph executions

            if snapshot.next:

                raise WorkflowError(
                    "Workflow has a pending execution",
                    status_code=409
                )

            # Validate duplicate event payload

            if cls.validate_event_replay(
                graph,
                config,
                request
            ):

                return cls.serialize_state(state)

            # Validate workflow transition

            cls.validate_transition(
                state,
                request.response_type
            )

            # Validate selected slot

            if request.response_type == "slot_selection":

                offered_slots = {
                    slot["slot_id"]
                    for slot in (
                        state.get("available_slots")
                        or []
                    )
                }

                if request.requested_slot_id not in offered_slots:

                    raise WorkflowError(
                        "Selected slot was not offered",
                        status_code=409
                    )

            # Prepare graph updates

            updates = {
                "event_id": request.event_id,

                "event_fingerprint": (
                    cls.generate_event_fingerprint(
                        request
                    )
                ),

                "dtmf_input": None,
                "no_answer": False,
                "customer_input": "",
                "requested_slot_id": None
            }

            # Keypad input

            if request.response_type == "dtmf":

                updates["dtmf_input"] = (
                    request.dtmf_input
                )

            # No answer

            elif request.response_type == "no_answer":

                updates["no_answer"] = True

            # Natural language response

            elif request.response_type == "text":

                updates["customer_input"] = (
                    request.customer_input
                )

            # Appointment slot selection

            elif request.response_type == "slot_selection":

                updates["requested_slot_id"] = (
                    request.requested_slot_id
                )

            # Execute LangGraph workflow

            result = graph.invoke(
                updates,
                config=config
            )

            return cls.serialize_state(result)