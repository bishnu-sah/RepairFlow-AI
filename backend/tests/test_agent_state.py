from pprint import pprint

from langgraph.graph import StateGraph, START, END

from app.graph.state import (
    AgentState,
    create_initial_state
)


def mock_calling_agent(state: AgentState):

    return {
        "intent": "confirm",
        "call_status": "answered",
        "current_agent": "calling_agent",

        "conversation": [
            {
                "speaker": "agent",
                "message": "Press 1 to confirm.",
                "language": "en"
            }
        ]
    }


def mock_detail_agent(state: AgentState):

    assert state["intent"] == "confirm"

    return {
        "current_agent": "detail_agent",

        "extracted_details": {
            "appliance_type": "AC",
            "problem_description": "AC not cooling",
            "landmark": "Near SBI Bank",
            "urgency": "normal"
        },

        "conversation": [
            {
                "speaker": "customer",
                "message": "My AC is not cooling.",
                "language": "en"
            }
        ],

        "details_complete": True
    }


def mock_decision_agent(state: AgentState):

    assert state["details_complete"] is True

    return {
        "current_agent": "decision_agent",
        "decision": "confirm",
        "decision_reason": "Customer confirmed appointment",
        "workflow_status": "completed"
    }


def main():

    state = create_initial_state(
        session_id="test-session-001",
        visit_id=1,
        customer_id=1,
        customer_name="Arjun Sharma",
        phone="MOCK-CUST-001"
    )

    assert state["intent"] == "unknown"

    print("Initial state creation: PASSED")

    # Create LangGraph workflow
    builder = StateGraph(AgentState)

    # Register agent nodes
    builder.add_node(
        "calling_agent",
        mock_calling_agent
    )

    builder.add_node(
        "detail_agent",
        mock_detail_agent
    )

    builder.add_node(
        "decision_agent",
        mock_decision_agent
    )

    # Connect agent nodes
    builder.add_edge(START, "calling_agent")

    builder.add_edge(
        "calling_agent",
        "detail_agent"
    )

    builder.add_edge(
        "detail_agent",
        "decision_agent"
    )

    builder.add_edge("decision_agent", END)

    # Compile graph
    graph = builder.compile()

    print("LangGraph compilation: PASSED")

    # Execute graph
    result = graph.invoke(state)

    assert result["intent"] == "confirm"

    print("Calling agent state update: PASSED")

    assert result["extracted_details"][
        "appliance_type"
    ] == "AC"

    print("Detail agent state update: PASSED")

    assert result["decision"] == "confirm"

    print("Decision agent state update: PASSED")

    assert len(result["conversation"]) == 2

    print("Conversation reducer: PASSED")

    assert result["visit_id"] == 1

    print("Shared state preservation: PASSED")

    assert result["workflow_status"] == "completed"

    print("Workflow completion: PASSED")

    print("-" * 45)

    print("ALL AGENT STATE TESTS PASSED")

    print("\nFinal state:")

    pprint(result)


if __name__ == "__main__":
    main()