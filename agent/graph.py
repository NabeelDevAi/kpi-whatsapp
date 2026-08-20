"""LangGraph StateGraph definition and turn entry point (SRS §4.2.3).

Edges follow the SRS flow table exactly, with one addition: if the
extraction LLM call fails, N4 routes straight to N10 so the user still
receives a polite retry message (SRS §3.2 LLM failure handling).
"""

import time

from langgraph.graph import END, StateGraph

from . import nodes
from .state import AgentState


def build_graph():
    g = StateGraph(AgentState)

    g.add_node("N1", nodes.load_state)
    g.add_node("N2", nodes.check_already_complete)
    g.add_node("N3", nodes.extract_kpis)
    g.add_node("N4", nodes.decide_case)
    g.add_node("N5", nodes.save_extracted)
    g.add_node("N6", nodes.update_pending)
    g.add_node("N7", nodes.check_complete)
    g.add_node("N8", nodes.build_summary_reply)
    g.add_node("N9", nodes.ask_next_kpi)
    g.add_node("N10", nodes.send_reply)
    g.add_node("N11", nodes.case4_reply)

    g.set_entry_point("N1")
    g.add_edge("N1", "N2")
    g.add_conditional_edges("N2", nodes.route_after_n2,
                            {"complete": "N11", "pending": "N3"})
    g.add_edge("N3", "N4")
    g.add_conditional_edges("N4", nodes.route_after_n4,
                            {"has_data": "N5", "no_data": "N9", "error": "N10"})
    g.add_edge("N5", "N6")
    g.add_edge("N6", "N7")
    g.add_conditional_edges("N7", nodes.route_after_n7,
                            {"complete": "N8", "pending": "N9"})
    g.add_edge("N8", "N10")
    g.add_edge("N9", "N10")
    g.add_edge("N11", "N10")
    g.add_edge("N10", END)

    return g.compile()


_compiled_graph = None


def get_graph():
    global _compiled_graph
    if _compiled_graph is None:
        _compiled_graph = build_graph()
    return _compiled_graph


def run_agent_turn(phone_number, message):
    """Run one full agent turn synchronously. Returns the final state."""
    initial_state = {
        "phone_number": phone_number,
        "incoming_message": message,
        "_turn_started": time.monotonic(),
        "nodes_executed": [],
        "node_traces": [],
        "llm_calls": [],
        "extracted_this_turn": {},
        "error": None,
    }
    return get_graph().invoke(initial_state)
