from unittest.mock import patch

from app.graph.state import create_initial_state
from app.graph.router import route_after_rag
from app.agents.rag_agent import rag_agent

from app.schemas.rag_schema import (
    RAGResponse,
    RetrievedDocument
)


def main():

    state = create_initial_state(
        session_id="test-rag-agent",
        visit_id=1,
        customer_id=1,
        customer_name="Arjun Sharma",
        phone="MOCK-CUST-001"
    )

    state["intent"] = "question"

    state["appointment_intent"] = "confirm"

    state["rag_query"] = (
        "How much does AC cleaning cost?"
    )

    state["event_id"] = "rag-test-001"

    with (
        patch(
            "app.agents.rag_agent."
            "RAGService.answer_question"
        ) as mock_rag,

        patch(
            "app.agents.rag_agent."
            "AuditService.save_transcript"
        ),

        patch(
            "app.agents.rag_agent."
            "AuditService.save_agent_execution"
        )
    ):

        # Test 1: Successful answer
        mock_rag.return_value = RAGResponse(
            query=state["rag_query"],
            answer="AC cleaning costs INR 599.",
            answer_found=True,
            requires_human=False,
            source_ids=["SRV002"],
            retrieved_documents=[
                RetrievedDocument(
                    document_id="SRV002",
                    source="price_list.json",
                    content="AC cleaning costs INR 599.",
                    score=0.7439
                )
            ]
        )

        result = rag_agent(state)

        assert result["rag_answer_found"] is True

        assert "599" in result["rag_answer"]

        assert result["requires_human"] is False

        print("Successful RAG answer: PASSED")

        # Test 2: Appointment intent preservation
        assert result["intent"] == "confirm"

        assert result["appointment_intent"] == "confirm"

        print("Appointment intent preservation: PASSED")

        # Test 3: Source preservation
        assert result["rag_source_ids"] == ["SRV002"]

        assert len(result["retrieved_context"]) == 1

        print("Source preservation: PASSED")

        # Test 4: Conversation continuation
        assert result["next_action"] == "await_details"

        assert (
            result["workflow_status"]
            == "awaiting_input"
        )

        assert route_after_rag(result) == "end"

        print("Conversation continuation: PASSED")

        # Test 5: Consumed input cleanup
        assert result["rag_query"] == ""

        assert result["customer_input"] == ""

        print("Consumed input cleanup: PASSED")

        # Test 6: Missing detail follow-up
        result = rag_agent({
            **state,
            "extracted_details": {
                "appliance_type": "AC",
                "problem_description": "Not cooling"
            }
        })

        assert "landmark" in result["agent_response"]

        print("Missing detail follow-up: PASSED")

        # Test 7: Unknown answer
        mock_rag.return_value = RAGResponse(
            query="What is the compressor repair price?",
            answer="Human assistance is required.",
            answer_found=False,
            requires_human=True,
            escalation_reason="Unknown repair price"
        )

        result = rag_agent({
            **state,
            "rag_query": (
                "What is the compressor repair price?"
            ),
            "event_id": "rag-test-002"
        })

        assert result["requires_human"] is True

        assert result["next_action"] == "human_review"

        assert route_after_rag(result) == "human_review"

        print("Unknown answer escalation: PASSED")

        # Test 8: Missing query
        result = rag_agent({
            **state,
            "rag_query": ""
        })

        assert result["requires_human"] is True

        assert result["next_action"] == "human_review"

        print("Missing query handling: PASSED")

        # Test 9: RAG service failure
        mock_rag.side_effect = RuntimeError(
            "Simulated RAG failure"
        )

        result = rag_agent({
            **state,
            "event_id": "rag-test-003"
        })

        assert result["requires_human"] is True

        assert result["next_action"] == "human_review"

        print("RAG service failure handling: PASSED")

    print("-" * 50)

    print("ALL RAG AGENT TESTS PASSED")


if __name__ == "__main__":
    main()
