from langgraph.graph import END, StateGraph

from llc.agents.content import content_node
from llc.agents.progress import progress_node
from llc.agents.quiz import quiz_node
from llc.agents.supervisor import supervisor_node
from llc.state import LearnerState


def _route(state: LearnerState) -> str:
    return state.get("next_agent", "end")


def build_graph():
    g = StateGraph(LearnerState)
    g.add_node("supervisor", supervisor_node)
    g.add_node("content", content_node)
    g.add_node("quiz", quiz_node)
    g.add_node("progress", progress_node)

    g.set_entry_point("supervisor")
    g.add_conditional_edges(
        "supervisor",
        _route,
        {"content": "content", "quiz": "quiz", "progress": "progress", "end": END},
    )
    for node in ("content", "quiz", "progress"):
        g.add_edge(node, "supervisor")

    return g.compile()
