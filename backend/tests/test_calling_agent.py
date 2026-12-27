from unittest.mock import patch, MagicMock

from app.graph.state import create_initial_state

from app.agents.calling_agent import calling_agent

from app.graph.router import route_after_calling

from app.services.calling_service import CallingService


def main():

    state = create_initial_state(
        session_id="test-calling-agent",
        visit_id=1,
        customer_id=1,
        customer_name="Arjun Sharma",
        phone="MOCK-CUST-001"
    )

    # Test initial prompt
    result = calling_agent(state)

    assert result["next_action"] == "await_response"

    assert result["agent_response"]

    print("Initial calling prompt: PASSED")

    test_cases = [
        ("1", False, 1, "confirm", "detail_agent"),
        ("2", False, 1, "cancel", "decision_agent"),
        ("3", False, 1, "reschedule", "detail_agent"),
        ("7", False, 1, "unknown", "retry"),
        ("7", False, 3, "unknown", "human_review"),
        (None, True, 1, "unknown", "retry_later"),
        (None, True, 3, "unknown", "end_call")
    ]

    with (
        patch(
            "app.agents.calling_agent.SessionLocal"
        ) as mock_session,

        patch(
            "app.agents.calling_agent."
            "CallingService.process_response"
        ) as mock_process,

        patch(
            "app.agents.calling_agent."
            "AuditService.save_transcript"
        ) as mock_audit
    ):

        mock_session.begin.return_value.__enter__.return_value = (
            MagicMock()
        )

        for index, case in enumerate(test_cases):

            key, no_answer, attempt, intent, action = case

            state.update({
                "dtmf_input": key,
                "no_answer": no_answer,
                "attempt_number": attempt,
                "event_id": f"test-event-{index}",
                "next_action": "await_response"
            })

            mock_process.return_value = {
                **CallingService.classify_response(
                    dtmf_input=key,
                    no_answer=no_answer,
                    attempt_number=attempt
                ),
                "duplicate": False
            }

            result = calling_agent(state)

            assert result["intent"] == intent

            assert result["next_action"] == action

            expected_route = (
                action
                if action in [
                    "detail_agent",
                    "decision_agent",
                    "human_review"
                ]
                else "end"
            )

            assert (
                route_after_calling(result)
                == expected_route
            )

            print(
                f"Input={key}, "
                f"attempt={attempt}, "
                f"action={action}: PASSED"
            )

        # Duplicate event test
        mock_process.return_value = {
            "duplicate": True,
            "next_action": "ignore"
        }

        mock_audit.reset_mock()

        result = calling_agent(state)

        assert result["next_action"] == "ignore"

        mock_audit.assert_not_called()

        print("Duplicate event handling: PASSED")

    print("-" * 45)

    print("ALL CALLING AGENT TESTS PASSED")


if __name__ == "__main__":
    main()