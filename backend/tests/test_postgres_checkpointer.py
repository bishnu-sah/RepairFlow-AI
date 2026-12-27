from uuid import uuid4

from app.graph.builder import build_graph

from app.graph.state import create_initial_state

from app.graph.checkpointer import checkpoint_context


def main():

    session_id = f"checkpoint-test-{uuid4()}"

    config = {
        "configurable": {
            "thread_id": session_id
        }
    }

    # =====================================
    # PHASE 1: Create persistent checkpoint
    # =====================================

    with checkpoint_context() as checkpointer:

        graph = build_graph(
            checkpointer=checkpointer
        )

        state = create_initial_state(
            session_id=session_id,
            visit_id=1,
            customer_id=1,
            customer_name="Mock Customer",
            phone="MOCK-CHECKPOINT",
            language="en"
        )

        state["event_id"] = (
            f"{session_id}:start"
        )

        result = graph.invoke(
            state,
            config=config
        )

        assert (
            result["current_agent"]
            == "calling_agent"
        )

        assert (
            result["next_action"]
            == "await_response"
        )

        print("Persistent graph execution: PASSED")

        checkpoint = graph.get_state(config)

        assert (
            checkpoint.values["session_id"]
            == session_id
        )

        print("Checkpoint creation: PASSED")

        original_conversation = (
            checkpoint.values["conversation"]
        )

        print("Closing first connection pool...")

    # =====================================
    # PHASE 2: Simulate backend recreation
    # =====================================

    with checkpoint_context() as checkpointer:

        recovered_graph = build_graph(
            checkpointer=checkpointer
        )

        recovered_checkpoint = (
            recovered_graph.get_state(config)
        )

        recovered_state = (
            recovered_checkpoint.values
        )

        assert (
            recovered_state["session_id"]
            == session_id
        )

        print("Session recovery: PASSED")

        assert (
            recovered_state["next_action"]
            == "await_response"
        )

        print("Workflow state recovery: PASSED")

        assert (
            recovered_state["conversation"]
            == original_conversation
        )

        print("Conversation recovery: PASSED")

        assert (
            recovered_state["current_agent"]
            == "calling_agent"
        )

        print("Agent state recovery: PASSED")

        print("\nRecovered state:")

        print(
            "Session ID:",
            recovered_state["session_id"]
        )

        print(
            "Current Agent:",
            recovered_state["current_agent"]
        )

        print(
            "Next Action:",
            recovered_state["next_action"]
        )

        print(
            "Agent Response:",
            recovered_state["agent_response"]
        )

        # Remove test checkpoint data
        checkpointer.delete_thread(session_id)

        print("\nTest checkpoints cleaned up")

    print("-" * 60)

    print("ALL 6 POSTGRES CHECKPOINT TESTS PASSED")


if __name__ == "__main__":

    main()