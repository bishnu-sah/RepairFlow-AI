from unittest.mock import MagicMock

from app.schemas.call_schema import CallRespondRequest

from app.services.call_workflow_service import (
    CallWorkflowService,
    WorkflowError
)


def main():

    service = CallWorkflowService

    request_one = CallRespondRequest(
        event_id="event-001",
        response_type="dtmf",
        dtmf_input="1"
    )

    request_two = CallRespondRequest(
        event_id="event-001",
        response_type="dtmf",
        dtmf_input="1"
    )

    conflicting_request = CallRespondRequest(
        event_id="event-001",
        response_type="dtmf",
        dtmf_input="2"
    )

    # TEST 1: Identical payload fingerprints

    fingerprint_one = service.generate_event_fingerprint(
        request_one
    )

    fingerprint_two = service.generate_event_fingerprint(
        request_two
    )

    assert fingerprint_one == fingerprint_two

    print("Identical payload fingerprint: PASSED")

    # TEST 2: Different payload fingerprints

    conflicting_fingerprint = (
        service.generate_event_fingerprint(
            conflicting_request
        )
    )

    assert fingerprint_one != conflicting_fingerprint

    print("Different payload fingerprint: PASSED")

    # TEST 3: SHA-256 length

    assert len(fingerprint_one) == 64

    print("SHA-256 fingerprint length: PASSED")

    # Mock persistent checkpoint

    graph = MagicMock()

    checkpoint = MagicMock()

    checkpoint.values = {
        "event_id": "event-001",
        "event_fingerprint": fingerprint_one
    }

    graph.get_state_history.return_value = [
        checkpoint
    ]

    config = service.get_config("test-session")

    # TEST 4: Identical event replay

    assert service.validate_event_replay(
        graph,
        config,
        request_two
    )

    print("Identical event replay: PASSED")

    # TEST 5: Conflicting event replay

    try:

        service.validate_event_replay(
            graph,
            config,
            conflicting_request
        )

    except WorkflowError as error:

        assert error.status_code == 409

        print("Conflicting event rejection: PASSED")

    else:

        raise AssertionError(
            "Expected conflicting event rejection"
        )

    # TEST 6: New event

    new_request = CallRespondRequest(
        event_id="event-002",
        response_type="dtmf",
        dtmf_input="1"
    )

    assert not service.validate_event_replay(
        graph,
        config,
        new_request
    )

    print("New event accepted: PASSED")

    # TEST 7: Legacy checkpoint protection

    checkpoint.values = {
        "event_id": "event-001"
    }

    try:

        service.validate_event_replay(
            graph,
            config,
            request_one
        )

    except WorkflowError as error:

        assert error.status_code == 409

        print("Legacy checkpoint protection: PASSED")

    else:

        raise AssertionError(
            "Expected legacy checkpoint rejection"
        )

    print("=" * 60)

    print("ALL 7 IDEMPOTENCY TESTS PASSED")

    print("=" * 60)


if __name__ == "__main__":

    main()