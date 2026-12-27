from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.call_response import CallResponse


class CallRepository:

    @staticmethod
    def get_by_event_id(
        db: Session,
        event_id: str
    ):

        statement = select(CallResponse).where(
            CallResponse.event_id == event_id
        )

        return db.scalar(statement)

    @staticmethod
    def create_response(
        db: Session,
        visit_id: int,
        session_id: str,
        event_id: str,
        call_status: str,
        dtmf_input: str | None = None,
        response: str | None = None,
        intent: str | None = None,
        attempt_number: int = 1
    ):

        existing = CallRepository.get_by_event_id(
            db, event_id
        )

        if existing is not None:
            return existing

        call_response = CallResponse(
            visit_id=visit_id,
            session_id=session_id,
            event_id=event_id,
            call_status=call_status,
            dtmf_input=dtmf_input,
            response=response,
            intent=intent,
            attempt_number=attempt_number
        )

        db.add(call_response)
        db.flush()

        return call_response

    @staticmethod
    def get_by_visit(
        db: Session,
        visit_id: int
    ):

        statement = (
            select(CallResponse)
            .where(CallResponse.visit_id == visit_id)
            .order_by(CallResponse.created_at)
        )

        return db.scalars(statement).all()

    @staticmethod
    def get_by_session(
        db: Session,
        session_id: str
    ):

        statement = (
            select(CallResponse)
            .where(
                CallResponse.session_id == session_id
            )
            .order_by(CallResponse.created_at)
        )

        return db.scalars(statement).all()