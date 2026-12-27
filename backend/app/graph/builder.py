from app.core.observability import configure_langsmith

configure_langsmith()
from langgraph.graph import (
    StateGraph,
    START,
    END
)

from langgraph.checkpoint.memory import InMemorySaver

# Shared graph state
from app.graph.state import AgentState

# Routing functions
from app.graph.router import (
    route_entry,
    route_after_calling,
    route_after_detail,
    route_after_rag,
    route_after_decision,
    route_after_human_review
)

# Agent nodes
from app.agents.calling_agent import calling_agent
from app.agents.detail_agent import detail_agent
from app.agents.rag_agent import rag_agent
from app.agents.decision_agent import decision_agent
from app.agents.human_review_agent import human_review_agent

# Human-in-the-Loop nodes
from app.graph.human_interrupt import human_interrupt_node
from app.graph.human_resolution import human_resolution_node


def build_graph(checkpointer=None):

    # Initialize workflow
    workflow = StateGraph(AgentState)

    # =====================================
    # 1. REGISTER AGENT NODES
    # =====================================

    workflow.add_node(
        "calling_agent",
        calling_agent
    )

    workflow.add_node(
        "detail_agent",
        detail_agent
    )

    workflow.add_node(
        "rag_agent",
        rag_agent
    )

    workflow.add_node(
        "decision_agent",
        decision_agent
    )

    workflow.add_node(
        "human_review",
        human_review_agent
    )

    # =====================================
    # 2. REGISTER HUMAN WORKFLOW NODES
    # =====================================

    workflow.add_node(
        "human_interrupt",
        human_interrupt_node
    )

    workflow.add_node(
        "human_resolution",
        human_resolution_node
    )

    # =====================================
    # 3. ENTRY ROUTING
    # =====================================

    workflow.add_conditional_edges(
        START,
        route_entry,
        {
            "calling_agent": "calling_agent",
            "detail_agent": "detail_agent",
            "rag_agent": "rag_agent",
            "decision_agent": "decision_agent",
            "human_review": "human_review",
            "end": END
        }
    )

    # =====================================
    # 4. CALLING AGENT ROUTING
    # =====================================

    workflow.add_conditional_edges(
        "calling_agent",
        route_after_calling,
        {
            "detail_agent": "detail_agent",
            "decision_agent": "decision_agent",
            "human_review": "human_review",
            "end": END
        }
    )

    # =====================================
    # 5. DETAIL AGENT ROUTING
    # =====================================

    workflow.add_conditional_edges(
        "detail_agent",
        route_after_detail,
        {
            "decision_agent": "decision_agent",
            "rag_agent": "rag_agent",
            "human_review": "human_review",
            "end": END
        }
    )

    # =====================================
    # 6. RAG AGENT ROUTING
    # =====================================

    workflow.add_conditional_edges(
        "rag_agent",
        route_after_rag,
        {
            "detail_agent": "detail_agent",
            "human_review": "human_review",
            "end": END
        }
    )

    # =====================================
    # 7. DECISION AGENT ROUTING
    # =====================================

    workflow.add_conditional_edges(
        "decision_agent",
        route_after_decision,
        {
            "human_review": "human_review",
            "end": END
        }
    )

    # =====================================
    # 8. HUMAN REVIEW ROUTING
    # =====================================

    workflow.add_conditional_edges(
        "human_review",
        route_after_human_review,
        {
            "human_interrupt": "human_interrupt",
            "end": END
        }
    )

    # =====================================
    # 9. HUMAN RESOLUTION WORKFLOW
    # =====================================

    # After the human operator submits a decision,
    # execute the resolution processing node.

    workflow.add_edge(
        "human_interrupt",
        "human_resolution"
    )

    # Finish workflow after processing resolution.

    workflow.add_edge(
        "human_resolution",
        END
    )

    # =====================================
    # 10. CONFIGURE CHECKPOINTER
    # =====================================

    # Use in-memory checkpointing by default.
    # PostgreSQL checkpointer can be injected.

    if checkpointer is None:

        checkpointer = InMemorySaver()

    # =====================================
    # 11. COMPILE GRAPH
    # =====================================

    graph = workflow.compile(
        checkpointer=checkpointer
    )

    return graph


# Default graph for development and testing
graph = build_graph()