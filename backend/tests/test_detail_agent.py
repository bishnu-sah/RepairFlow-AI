from unittest.mock import patch

from app.graph.state import create_initial_state
from app.agents.detail_agent import detail_agent
from app.graph.router import route_after_detail
from app.schemas.agent_schema import CustomerDetails


def main():

    state = create_initial_state(
        session_id="test-detail-agent",
        visit_id=1,
        customer_id=1,
        customer_name="Arjun Sharma",
        phone="MOCK-CUST-001"
    )

    state["intent"] = "confirm"

    result = detail_agent(state)

    assert result["next_action"] == "await_details"

    print("Initial detail prompt: PASSED")

    test_cases = [
        (
            "Complete appointment details",
            "My AC is not cooling. Near SBI Bank. 9 to 11 AM.",
            CustomerDetails(
                intent="confirm",
                appliance_type="AC",
                problem_description="Not cooling",
                landmark="Near SBI Bank",
                preferred_slot="09:00-11:00",
                language="en"
            ),
            "decision_agent"
        ),
        (
            "Missing details",
            "My AC is not cooling.",
            CustomerDetails(
                intent="confirm",
                appliance_type="AC",
                problem_description="Not cooling",
                language="en"
            ),
            "await_details"
        ),
        (
            "Customer cancellation",
            "Please cancel my appointment.",
            CustomerDetails(
                intent="cancel",
                language="en"
            ),
            "decision_agent"
        ),
        (
            "Pricing question",
            "How much does AC repair cost?",
            CustomerDetails(
                intent="question",
                customer_question="How much does AC repair cost?",
                language="en"
            ),
            "rag_agent"
        ),
        (
            "Urgent safety override",
            "There is a burning smell.",
            CustomerDetails(
                intent="confirm",
                urgency="normal",
                language="en"
            ),
            "human_review"
        ),
        (
            "Customer opt-out override",
            "Do not call me again.",
            CustomerDetails(
                intent="confirm",
                language="en"
            ),
            "decision_agent"
        ),
        (
            "Unclear time",
            "Come sometime after lunch, maybe.",
            CustomerDetails(
                intent="confirm",
                preferred_slot=None,
                language="en"
            ),
            "await_details"
        )
    ]

    with (
        patch(
            "app.agents.detail_agent."
            "ExtractionService.extract_details"
        ) as mock_extract,

        patch(
            "app.agents.detail_agent."
            "AuditService.save_transcript"
        ),

        patch(
            "app.agents.detail_agent."
            "AuditService.save_extracted_details"
        )
    ):

        for index, case in enumerate(test_cases):

            name, customer_input, extracted, action = case

            test_state = {
                **state,
                "customer_input": customer_input,
                "event_id": f"detail-test-{index}"
            }

            mock_extract.return_value = extracted

            result = detail_agent(test_state)

            assert result["next_action"] == action, (
                f"{name}: expected {action}, "
                f"received {result['next_action']}"
            )

            expected_route = (
                "end"
                if action == "await_details"
                else action
            )

            assert (
                route_after_detail(result)
                == expected_route
            )

            if name == "Urgent safety override":

                assert result["urgency"] == "urgent"
                assert result["requires_human"] is True

            if name == "Customer opt-out override":

                assert result["do_not_call"] is True
                assert result["intent"] == "opt_out"

            print(f"{name}: PASSED")

        # Test clarification limit
        mock_extract.return_value = CustomerDetails(
            intent="confirm"
        )

        result = detail_agent({
            **state,
            "customer_input": "I don't know.",
            "clarification_count": 2,
            "event_id": "clarification-limit"
        })

        assert result["requires_human"] is True
        assert result["next_action"] == "human_review"

        print("Maximum clarification limit: PASSED")

        # Test LLM failure
        mock_extract.side_effect = RuntimeError(
            "Simulated API failure"
        )

        result = detail_agent({
            **state,
            "customer_input": "My AC is not working.",
            "event_id": "llm-failure"
        })

        assert result["requires_human"] is True
        assert result["next_action"] == "human_review"

        print("LLM failure handling: PASSED")

    print("-" * 45)
    print("ALL DETAIL AGENT TESTS PASSED")


if __name__ == "__main__":
    main()