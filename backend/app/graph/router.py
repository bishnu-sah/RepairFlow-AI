from app.graph.state import AgentState


# Calling Agent Router
def route_after_calling(state: AgentState) -> str:

    next_action = state.get("next_action")

    routes = {
        "detail_agent": "detail_agent",
        "decision_agent": "decision_agent",
        "human_review": "human_review",
        "await_response": "end",
        "retry": "end",
        "retry_later": "end",
        "end_call": "end",
        "ignore": "end"
    }

    if next_action not in routes:

        raise ValueError(
            f"Unsupported calling action: {next_action}"
        )

    return routes[next_action]


# Detail Agent Router
def route_after_detail(state: AgentState) -> str:

    next_action = state.get("next_action")

    routes = {
        "decision_agent": "decision_agent",
        "rag_agent": "rag_agent",
        "human_review": "human_review",
        "await_details": "end",
        "end_call": "end"
    }

    if next_action not in routes:

        raise ValueError(
            f"Unsupported detail action: {next_action}"
        )

    return routes[next_action]


# RAG Agent Router
def route_after_rag(state: AgentState) -> str:

    next_action = state.get("next_action")

    routes = {
        "detail_agent": "detail_agent",
        "human_review": "human_review",
        "await_details": "end",
        "end_call": "end"
    }

    if next_action not in routes:

        raise ValueError(
            f"Unsupported RAG action: {next_action}"
        )

    return routes[next_action]
# Decision Agent Router
def route_after_decision(state: AgentState) -> str:

    next_action = state.get("next_action")

    routes = {
        "human_review": "human_review",
        "await_slot_selection": "end",
        "end_call": "end"
    }

    if next_action not in routes:

        raise ValueError(
            f"Unsupported decision action: {next_action}"
        )

    return routes[next_action]
# Human Review Agent Router
def route_after_human_review(
    state: AgentState
) -> str:

    next_action = state.get("next_action")

    routes = {
        "await_human_review": "human_interrupt",
        "end_call": "end"
    }

    if next_action not in routes:

        raise ValueError(
            f"Unsupported human review action: "
            f"{next_action}"
        )

    return routes[next_action]
# Human Review Agent Router
def route_after_human_review(state: AgentState) -> str:

    next_action = state.get("next_action")

    if next_action == "await_human_review":
        return "human_interrupt"

    if next_action == "end_call":
        return "end"

    raise ValueError(
        f"Unsupported human review action: {next_action}"
    )
    
    return routes[next_action]
# Workflow Entry Router
def route_entry(state: AgentState) -> str:

    next_action = state.get(
        "next_action",
        "start_call"
    )

    routes = {
        "start_call": "calling_agent",
        "await_response": "calling_agent",
        "retry": "calling_agent",
        "retry_later": "calling_agent",

        "await_details": "detail_agent",

        "await_slot_selection": "decision_agent",

        "detail_agent": "detail_agent",
        "decision_agent": "decision_agent",
        "rag_agent": "rag_agent",
        "human_review": "human_review",

        "await_human_review": "end",
        "end_call": "end",
        "ignore": "end"
    }

    if next_action not in routes:

        raise ValueError(
            f"Unsupported entry action: {next_action}"
        )

    return routes[next_action]