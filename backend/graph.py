from langgraph.graph import END, START, StateGraph
from .nodes import (
    planner_node, researcher_node, writer_node, finalize_node,
    route_after_planning, dispatch_writers,
)
from .state import BlogState

def build_graph():
    graph = StateGraph(BlogState)
    graph.add_node("planner", planner_node)
    graph.add_node("researcher", researcher_node)
    graph.add_node("writer", writer_node)
    graph.add_node("finalize", finalize_node)

    graph.add_edge(START, "planner")
    graph.add_conditional_edges("planner", route_after_planning)
    graph.add_conditional_edges("researcher", dispatch_writers)
    graph.add_edge("writer", "finalize")
    graph.add_edge("finalize", END)
    return graph.compile()
