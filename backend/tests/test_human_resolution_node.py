from unittest.mock import patch

from app.graph.state import create_initial_state

from app.graph.human_resolution import (
    human_resolution_node
)


def main():

    state = create_initial_state(
        session_id="resolution-node-test",
        visit_id=1,
        customer_id=1,
        customer_name="Mock Customer",
        phone="MOCK-CUSTOMER",
        language="en"
    )

    state.update({
        "human_task_id": 101,

        "requires_human": True,

        "human_resolution": {
            "action": "cancel_visit",
            "operator_name": "Test Operator",
            "notes": "Customer requested cancellation"
        }
    })

    with (
        patch(
            "app.graph.human_resolution.SessionLocal.begin"
        ),

        patch(
            "app.graph.human_resolution."
            "HumanResolutionService.process_resolution"
        ) as mock_service,

        patch(
            "app.graph.human_resolution."
            "AuditService.save_decision"
        ),

        patch(
            "app.graph.human_resolution."
            "AuditService.save_agent_execution"
        )
    ):

        # =====================================
        # TEST 1: Successful resolution
        # =====================================

        mock_service.return_value = {
            "task_id": 101,
            "visit_id": 1,
            "status": "resolved",
            "action": "cancel_visit",
            "duplicate": False,
            "result": {
                "status": "cancelled"
            }
        }

        result = human_resolution_node(state)

        assert result["workflow_status"] == "completed"

        assert result["requires_human"] is False

        assert result["decision"] == "cancel_visit"

        print("Successful resolution: PASSED")

        # =====================================
        # TEST 2: Duplicate resolution
        # =====================================

        mock_service.return_value = {
            "task_id": 101,
            "visit_id": 1,
            "status": "already_resolved",
            "duplicate": True
        }

        result = human_resolution_node(state)

        assert result["decision"] == "already_resolved"

        assert result["workflow_status"] == "completed"

        print("Duplicate resolution: PASSED")

        # =====================================
        # TEST 3: Manual safety handoff
        # =====================================

        safety_state = {
            **state,

            "human_resolution": {
                "action": "assign_safety_support",
                "operator_name": "Test Operator",
                "notes": "Urgent safety support required"
            }
        }

        mock_service.return_value = {
            "task_id": 101,
            "visit_id": 1,
            "status": "in_review",
            "action": "assign_safety_support",
            "duplicate": False,
            "result": {
                "status": "safety_handoff_required"
            }
        }

        result = human_resolution_node(safety_state)

        assert (
            result["workflow_status"]
            == "awaiting_manual_action"
        )

        assert result["requires_human"] is True

        print("Manual safety handoff: PASSED")

        # =====================================
        # TEST 4: Invalid operator response
        # =====================================

        invalid_state = {
            **state,

            "human_resolution": {
                "action": "invalid_action"
            }
        }

        mock_service.reset_mock()

        result = human_resolution_node(invalid_state)

        assert (
            result["workflow_status"]
            == "resolution_failed"
        )

        assert result["requires_human"] is True

        mock_service.assert_not_called()

        print("Invalid resolution protection: PASSED")

        # =====================================
        # TEST 5: Business rule rejection
        # =====================================

        mock_service.side_effect = ValueError(
            "Selected slot is unavailable"
        )

        result = human_resolution_node(state)

        assert (
            result["workflow_status"]
            == "resolution_failed"
        )

        assert result["requires_human"] is True

        assert (
            "Selected slot is unavailable"
            in result["errors"]
        )

        print("Business rule rejection: PASSED")

        # =====================================
        # TEST 6: Database failure
        # =====================================

        mock_service.side_effect = RuntimeError(
            "Simulated database failure"
        )

        result = human_resolution_node(state)

        assert (
            result["workflow_status"]
            == "resolution_failed"
        )

        assert result["requires_human"] is True

        print("Database failure handling: PASSED")

    print("-" * 60)

    print("ALL 6 HUMAN RESOLUTION NODE TESTS PASSED")


if __name__ == "__main__":

    main()