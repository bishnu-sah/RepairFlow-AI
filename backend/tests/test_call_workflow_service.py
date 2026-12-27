from unittest.mock import MagicMock

from app.services.call_workflow_service import (
    CallWorkflowService,
    WorkflowError
)


def expect_workflow_error(
    callback,
    expected_status
):

    try:

        callback()

    except WorkflowError as error:

        assert error.status_code == expected_status

        return

    raise AssertionError(
        "Expected WorkflowError was not raised"
    )


def main():

    # TEST 1: Stable session ID

    session_one = (
        CallWorkflowService.generate_session_id(1)
    )

    session_two = (
        CallWorkflowService.generate_session_id(1)
    )

    assert session_one == session_two

    print("Stable session ID: PASSED")

    # TEST 2: Unique visit sessions

    another_session = (
        CallWorkflowService.generate_session_id(2)
    )

    assert session_one != another_session

    print("Unique visit sessions: PASSED")

    # TEST 3: Graph configuration

    config = CallWorkflowService.get_config(
        session_one
    )

    assert (
        config["configurable"]["thread_id"]
        == session_one
    )

    print("Graph configuration: PASSED")

    # TEST 4: Valid keypad response

    CallWorkflowService.validate_transition(
        {"next_action": "await_response"},
        "dtmf"
    )

    print("Valid keypad transition: PASSED")

    # TEST 5: Valid no-answer response

    CallWorkflowService.validate_transition(
        {"next_action": "await_response"},
        "no_answer"
    )

    print("No-answer transition: PASSED")

    # TEST 6: Valid text response

    CallWorkflowService.validate_transition(
        {"next_action": "await_details"},
        "text"
    )

    print("Text transition: PASSED")

    # TEST 7: Valid slot selection

    CallWorkflowService.validate_transition(
        {"next_action": "await_slot_selection"},
        "slot_selection"
    )

    print("Slot selection transition: PASSED")

    # TEST 8: Invalid workflow transition

    expect_workflow_error(
        lambda: (
            CallWorkflowService.validate_transition(
                {"next_action": "await_response"},
                "slot_selection"
            )
        ),
        409
    )

    print("Invalid transition protection: PASSED")

    # TEST 9: Completed call protection

    expect_workflow_error(
        lambda: (
            CallWorkflowService.validate_transition(
                {"next_action": "end_call"},
                "text"
            )
        ),
        409
    )

    print("Completed call protection: PASSED")

    # TEST 10: Human review protection

    expect_workflow_error(
        lambda: (
            CallWorkflowService.validate_transition(
                {"next_action": "await_human_review"},
                "dtmf"
            )
        ),
        409
    )

    print("Human review protection: PASSED")

    # TEST 11: Missing session

    graph = MagicMock()

    graph.get_state.return_value.values = {}

    expect_workflow_error(
        lambda: CallWorkflowService.get_session(
            graph,
            "missing-session"
        ),
        404
    )

    print("Missing session protection: PASSED")

    # TEST 12: Duplicate event detection

    checkpoint = MagicMock()

    checkpoint.values = {
        "event_id": "event-001"
    }

    graph.get_state_history.return_value = [
        checkpoint
    ]

    assert CallWorkflowService.is_duplicate_event(
        graph,
        config,
        "event-001"
    )

    print("Duplicate event detection: PASSED")

    # TEST 13: New event detection

    assert not CallWorkflowService.is_duplicate_event(
        graph,
        config,
        "event-002"
    )

    print("New event detection: PASSED")

    print("=" * 60)

    print("ALL 13 WORKFLOW SERVICE TESTS PASSED")

    print("=" * 60)


if __name__ == "__main__":

    main()