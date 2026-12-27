from pydantic import ValidationError

from app.schemas.call_schema import (
    StartCallRequest,
    CallRespondRequest
)

from app.schemas.schedule_schema import (
    RescheduleRequest
)

from app.schemas.waiting_list_schema import (
    WaitingListAcceptRequest
)

from app.schemas.escalation_schema import (
    ResolveEscalationRequest
)


def expect_validation_error(callback):

    try:

        callback()

    except ValidationError:

        return

    raise AssertionError(
        "Expected validation error was not raised"
    )


def main():

    # TEST 1: Valid call initialization

    request = StartCallRequest(
        visit_id=1,
        language="en"
    )

    assert request.visit_id == 1

    print("Valid call initialization: PASSED")

    # TEST 2: Invalid visit ID

    expect_validation_error(
        lambda: StartCallRequest(
            visit_id=0
        )
    )

    print("Invalid visit ID protection: PASSED")

    # TEST 3: Invalid keypad input reaches agent

    request = CallRespondRequest(
        event_id="test-001",
        response_type="dtmf",
        dtmf_input="7"
    )

    assert request.dtmf_input == "7"

    print("Invalid keypad acceptance: PASSED")

    # TEST 4: Missing keypad input

    expect_validation_error(
        lambda: CallRespondRequest(
            event_id="test-002",
            response_type="dtmf"
        )
    )

    print("Missing keypad validation: PASSED")

    # TEST 5: Valid text response

    request = CallRespondRequest(
        event_id="test-003",
        response_type="text",
        customer_input="My AC is not cooling"
    )

    assert request.customer_input is not None

    print("Valid text response: PASSED")

    # TEST 6: Empty text response

    expect_validation_error(
        lambda: CallRespondRequest(
            event_id="test-004",
            response_type="text",
            customer_input="   "
        )
    )

    print("Empty text protection: PASSED")

    # TEST 7: No answer

    request = CallRespondRequest(
        event_id="test-005",
        response_type="no_answer"
    )

    assert request.dtmf_input is None

    print("No answer validation: PASSED")

    # TEST 8: Conflicting response fields

    expect_validation_error(
        lambda: CallRespondRequest(
            event_id="test-006",
            response_type="no_answer",
            dtmf_input="1"
        )
    )

    print("Conflicting fields protection: PASSED")

    # TEST 9: Valid slot selection

    request = CallRespondRequest(
        event_id="test-007",
        response_type="slot_selection",
        requested_slot_id=4
    )

    assert request.requested_slot_id == 4

    print("Slot selection validation: PASSED")

    # TEST 10: Invalid rescheduling slot

    expect_validation_error(
        lambda: RescheduleRequest(
            new_slot_id=-1
        )
    )

    print("Invalid reschedule slot: PASSED")

    # TEST 11: Waiting list acceptance

    request = WaitingListAcceptRequest(
        slot_id=4
    )

    assert request.slot_id == 4

    print("Waiting list acceptance: PASSED")

    # TEST 12: Valid human resolution

    request = ResolveEscalationRequest(
        action="cancel_visit",
        operator_name="Test Operator",
        notes="Customer requested cancellation"
    )

    assert request.action == "cancel_visit"

    print("Human resolution validation: PASSED")

    # TEST 13: Invalid human rescheduling

    expect_validation_error(
        lambda: ResolveEscalationRequest(
            action="reschedule_visit",
            operator_name="Test Operator",
            notes="Customer requested rescheduling"
        )
    )

    print("Missing resolution slot: PASSED")

    # TEST 14: Unexpected request fields

    expect_validation_error(
        lambda: StartCallRequest(
            visit_id=1,
            unknown_field="invalid"
        )
    )

    print("Unexpected field protection: PASSED")

    print("=" * 60)

    print("ALL 14 API SCHEMA TESTS PASSED")

    print("=" * 60)


if __name__ == "__main__":

    main()