from uuid import uuid4

from app.database.postgresql import SessionLocal
from app.services.calling_service import CallingService
from app.repositories import CustomerRepository


def main():

    with SessionLocal() as db:

        try:

            queue = CallingService.get_call_queue(db)

            assert len(queue) == 10

            print("Call queue:", len(queue))

            customer = queue[0]

            visit_id = customer["visit_id"]
            customer_id = customer["customer_id"]

            session_id = str(uuid4())

            test_cases = [
                ("1", False, 1, "detail_agent"),
                ("2", False, 1, "decision_agent"),
                ("3", False, 1, "detail_agent"),
                ("7", False, 1, "retry"),
                ("7", False, 3, "human_review"),
                (None, True, 1, "retry_later"),
                (None, True, 3, "end_call")
            ]

            for key, no_answer, attempt, expected in test_cases:

                result = CallingService.process_response(
                    db=db,
                    visit_id=visit_id,
                    session_id=session_id,
                    event_id=str(uuid4()),
                    dtmf_input=key,
                    no_answer=no_answer,
                    attempt_number=attempt
                )

                assert result["next_action"] == expected

                print(
                    f"Input: {key} | "
                    f"Attempt: {attempt} | "
                    f"Action: {expected} | PASSED"
                )

            # Duplicate event test
            event_id = str(uuid4())

            for index in range(2):

                result = CallingService.process_response(
                    db=db,
                    visit_id=visit_id,
                    session_id=session_id,
                    event_id=event_id,
                    dtmf_input="1"
                )

                assert result["duplicate"] == (index == 1)

            print("Duplicate event test: PASSED")

            # Opt-out test
            result = CallingService.process_opt_out(
                db, customer_id
            )

            assert result["do_not_call"] is True

            updated_customer = CustomerRepository.get_by_id(
                db, customer_id
            )

            assert updated_customer.do_not_call is True

            updated_queue = CallingService.get_call_queue(db)

            assert len(updated_queue) == 9

            print("Do-not-call test: PASSED")
            print("Updated call queue:", len(updated_queue))

            # Verify opted-out customer is blocked
            result = CallingService.process_response(
                db=db,
                visit_id=visit_id,
                session_id=session_id,
                event_id=str(uuid4()),
                dtmf_input="1"
            )

            assert result["next_action"] == "end_call"

            print("Opted-out customer blocked: PASSED")

            print("-" * 45)
            print("ALL CALLING SERVICE TESTS PASSED")

        finally:

            db.rollback()

            print("Test changes rolled back")


if __name__ == "__main__":
    main()