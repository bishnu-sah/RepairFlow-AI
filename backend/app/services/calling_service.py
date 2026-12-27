from sqlalchemy.orm import Session
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.models.customer import Customer
from app.models.call_response import CallResponse

from app.repositories import (
    CustomerRepository,
    VisitRepository,
    CallRepository
)


class CallingService:

    MAX_ATTEMPTS = 3

    @staticmethod
    def get_call_queue(db: Session):

        visits = VisitRepository.get_tomorrow_booked_visits(db)

        return [
            {
                "visit_id": visit.id,
                "customer_id": customer.id,
                "customer_name": customer.name,
                "phone": customer.phone,
                "appliance_type": visit.appliance_type,
                "language": customer.preferred_language
            }
            for visit, customer in visits
        ]

    @staticmethod
    def get_call_prompt(language: str = "en"):

        if language == "hi":

            return (
                "Kal ki service visit confirm karne ke liye "
                "1 dabayein, cancel karne ke liye 2, "
                "aur reschedule karne ke liye 3 dabayein."
            )

        return (
            "Press 1 to confirm tomorrow's visit, "
            "2 to cancel, or 3 to reschedule."
        )

    @staticmethod
    def classify_response(
        dtmf_input: str | None,
        no_answer: bool = False,
        attempt_number: int = 1
    ):

        if no_answer:

            return {
                "intent": "unknown",
                "call_status": "no_answer",
                "next_action": (
                    "retry_later"
                    if attempt_number < CallingService.MAX_ATTEMPTS
                    else "end_call"
                ),
                "message": "Customer did not answer."
            }

        responses = {
            "1": {
                "intent": "confirm",
                "call_status": "answered",
                "next_action": "detail_agent",
                "message": "Thank you for confirming."
            },
            "2": {
                "intent": "cancel",
                "call_status": "answered",
                "next_action": "decision_agent",
                "message": "We received your cancellation request."
            },
            "3": {
                "intent": "reschedule",
                "call_status": "answered",
                "next_action": "detail_agent",
                "message": "Please share your preferred time."
            }
        }

        if dtmf_input in responses:
            return responses[dtmf_input]

        return {
            "intent": "unknown",
            "call_status": "invalid_input",
            "next_action": (
                "retry"
                if attempt_number < CallingService.MAX_ATTEMPTS
                else "human_review"
            ),
            "message": "Invalid input. Please press 1, 2 or 3."
        }

    @staticmethod
    def process_response(
        db: Session,
        visit_id: int,
        session_id: str,
        event_id: str,
        dtmf_input: str | None = None,
        no_answer: bool = False,
        attempt_number: int = 1
    ):

        if attempt_number < 1:
            raise ValueError("Invalid attempt number")

        if no_answer and dtmf_input is not None:
            raise ValueError("Conflicting call input")

        visit = VisitRepository.get_by_id(db, visit_id)

        if visit is None:
            raise ValueError("Visit not found")

        # Serialize communication preference checks
        customer = db.scalar(
            select(Customer)
            .where(Customer.id == visit.customer_id)
            .with_for_update()
        )

        if customer is None:
            raise ValueError("Customer not found")

        if customer.do_not_call:
            return {
                "intent": "opt_out",
                "next_action": "end_call",
                "message": "Customer has opted out."
            }

        result = CallingService.classify_response(
            dtmf_input,
            no_answer,
            attempt_number
        )

        # Atomic duplicate event protection
        statement = (
            insert(CallResponse)
            .values(
                visit_id=visit_id,
                session_id=session_id,
                event_id=event_id,
                call_status=result["call_status"],
                dtmf_input=dtmf_input,
                response=result["message"],
                intent=result["intent"],
                attempt_number=attempt_number
            )
            .on_conflict_do_nothing(
                index_elements=["event_id"]
            )
            .returning(CallResponse.id)
        )

        response_id = db.scalar(statement)

        if response_id is None:

            existing = CallRepository.get_by_event_id(
                db, event_id
            )

            if (
                existing.visit_id != visit_id
                or existing.session_id != session_id
            ):
                raise ValueError("Event ID conflict")

            return {
                "duplicate": True,
                "next_action": "ignore",
                "response_id": existing.id
            }

        return {
            **result,
            "duplicate": False,
            "response_id": response_id
        }

    @staticmethod
    def process_opt_out(
        db: Session,
        customer_id: int
    ):

        customer = CustomerRepository.set_do_not_call(
            db, customer_id
        )

        if customer is None:
            raise ValueError("Customer not found")

        return {
            "customer_id": customer_id,
            "intent": "opt_out",
            "do_not_call": True,
            "next_action": "end_call",
            "message": "Your communication preference has been updated."
        }