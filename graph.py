"""Build the LangGraph workflow."""

from langgraph.graph import END, START, StateGraph

import nodes
from state import LeaveState


def build_graph():
    """Create and compile the request workflow."""
    graph = StateGraph(LeaveState)

    # Register workflow steps.
    graph.add_node("retrieve_policy", nodes.retrieve_policy)
    graph.add_node("interpret_policy", nodes.interpret_policy)
    graph.add_node("validate_request", nodes.validate_request)
    graph.add_node("reject_request", nodes.reject_request)
    graph.add_node("decide_leave", nodes.decide_leave)
    graph.add_node("answer_policy_question", nodes.answer_policy_question)
    graph.add_node("respond", nodes.respond)

    # Start with policy retrieval.
    graph.add_edge(START, "retrieve_policy")

    # Questions go straight to an answer, not through leave approval.
    graph.add_conditional_edges(
        "retrieve_policy",
        nodes.route_after_retrieval,
        {"question": "answer_policy_question", "request": "interpret_policy"},
    )

    graph.add_edge("interpret_policy", "validate_request")

    # Invalid requests are rejected before reaching the decision step.
    graph.add_conditional_edges(
        "validate_request",
        nodes.route_after_validation,
        {"invalid": "reject_request", "valid": "decide_leave"},
    )

    graph.add_edge("reject_request", "respond")
    graph.add_edge("decide_leave", "respond")
    graph.add_edge("respond", END)
    graph.add_edge("answer_policy_question", END)

    return graph.compile()


# Compile once and reuse in the app and tests.
APP = build_graph()
