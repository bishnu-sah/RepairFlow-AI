from app.core.observability import configure_langsmith

if not configure_langsmith():
    raise RuntimeError("LangSmith configuration failed")


from langsmith import traceable, Client

from tests.test_graph_integration import (
    main as run_graph_integration
)

from app.graph.builder import build_graph

from app.graph.state import create_initial_state

from uuid import uuid4


@traceable(
    name="RepairFlow-Successful-Agent-Workflow",
    run_type="chain",
    tags=[
        "repairflow",
        "integration",
        "success"
    ]
)
def successful_workflow():

    run_graph_integration()

    return {
        "status": "success",
        "workflow": "Customer appointment confirmation",
        "integration_checks": 7
    }


@traceable(
    name="RepairFlow-Failed-Agent-Workflow",
    run_type="chain",
    tags=[
        "repairflow",
        "integration",
        "expected-failure"
    ]
)
def failed_workflow():

    session_id = f"trace-failure-{uuid4()}"

    graph = build_graph()

    state = create_initial_state(
        session_id=session_id,
        visit_id=1,
        customer_id=1,
        customer_name="Mock Customer",
        phone="MOCK-CUSTOMER",
        language="en"
    )

    # Intentionally provide an unsupported routing action.
    # This tests actual graph error handling.

    state["next_action"] = "invalid_workflow_action"

    return graph.invoke(
        state,
        config={
            "configurable": {
                "thread_id": session_id
            }
        }
    )


def main():

    print("=" * 60)

    print("TEST 1: SUCCESSFUL AGENT WORKFLOW")

    print("=" * 60)

    result = successful_workflow()

    print("Successful trace result:", result)

    print("\n" + "=" * 60)

    print("TEST 2: FAILED AGENT WORKFLOW")

    print("=" * 60)

    try:

        failed_workflow()

    except ValueError as exc:

        print("Expected workflow failure:", str(exc))

    else:

        raise AssertionError(
            "The invalid routing action should have failed"
        )

    finally:

        Client().flush()

    print("\n" + "=" * 60)

    print("SUCCESSFUL AND FAILED TRACE TESTS COMPLETED")

    print("Check the repairflow-ai LangSmith project")

    print("=" * 60)


if __name__ == "__main__":

    main()