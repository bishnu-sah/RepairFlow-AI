from uuid import uuid4

from langgraph.graph import (
    StateGraph,
    START,
    END
)

from langgraph.types import Command

from langgraph.checkpoint.memory import InMemorySaver

from app.graph.state import (
    AgentState,
    create_initial_state
)

from app.graph.human_interrupt import human_interrupt_node


def main():

    workflow = StateGraph(AgentState)

    workflow.add_node(
        "human_interrupt",
        human_interrupt_node
    )

    workflow.add_edge(
        START,
        "human_interrupt"
    )

    workflow.add_edge(
        "human_interrupt",
        END
    )

    graph = workflow.compile(
        checkpointer=InMemorySaver()
    )

    session_id = f"human-test-{uuid4()}"

    config = {
        "configurable": {
            "thread_id": session_id
        }
    }

    state = create_initial_state(
        session_id=session_id,
        visit_id=1,
        customer_id=1,
        customer_name="Mock Customer",
        phone="MOCK-CUSTOMER",
        language="en"
    )

    state.update({
        "human_task_id": 101,

        "requires_human": True,

        "urgency": "urgent",

        "escalation_priority": "urgent",

        "escalation_reason": (
            "Potential appliance safety hazard"
        ),

        "workflow_status": "awaiting_human"
    })

    # TEST 1: Suspend workflow

    result = graph.invoke(
        state,
        config=config
    )

    assert "__interrupt__" in result

    print("Workflow interruption: PASSED")

    # TEST 2: Verify review payload

    payload = result["__interrupt__"][0].value

    assert payload["task_id"] == 101

    assert payload["priority"] == "urgent"

    print("Human review payload: PASSED")

    print("\nInterrupt payload:")

    print(payload)

    # TEST 3: Verify suspended state

    checkpoint = graph.get_state(config)

    assert "human_interrupt" in checkpoint.next

    print("\nSuspended checkpoint: PASSED")

    # TEST 4: Resume workflow

    resolution = {
        "action": "assign_safety_support",

        "operator_name": "Mock Operator",

        "notes": "Arrange urgent safety assistance"
    }

    result = graph.invoke(
        Command(resume=resolution),
        config=config
    )

    assert (
        result["human_resolution"]
        == resolution
    )

    print("Workflow resume: PASSED")

    # TEST 5: Verify resolution state

    assert (
        result["workflow_status"]
        == "resolution_received"
    )

    assert (
        result["next_action"]
        == "await_resolution_processing"
    )

    assert result["requires_human"] is True

    print("Resolution state: PASSED")

    # TEST 6: Verify node execution finished

    checkpoint = graph.get_state(config)

    assert len(checkpoint.next) == 0

    print("Interrupt node completion: PASSED")

    print("-" * 60)

    print("ALL 6 HUMAN INTERRUPT TESTS PASSED")


if __name__ == "__main__":

    main()