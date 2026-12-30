"""Bounded LangGraph workflow. DB-backed tool commits are the durable checkpoints."""
from typing import Literal
from typing_extensions import TypedDict


class State(TypedDict):
    stage: str


def route(state: State) -> Literal["draft", "assets", "video", "end"]:
    return {"discovered": "draft", "drafted": "assets", "assets_ready": "video"}.get(state["stage"], "end")


def build_graph(tools):
    """No arbitrary model-generated tool names or autonomous publishing."""
    from langgraph.graph import END, START, StateGraph
    graph = StateGraph(State)
    def make_node(action):
        def node(state: State):
            return {"stage": getattr(tools, action)()}
        return node
    for name in ("draft", "assets", "video"):
        graph.add_node(name, make_node(name))
    routes = {"draft": "draft", "assets": "assets", "video": "video", "end": END}
    graph.add_conditional_edges(START, route, routes)
    for node in ("draft", "assets", "video"):
        graph.add_conditional_edges(node, route, routes)
    return graph.compile()


def run_graph(tools, stage):
    return build_graph(tools).invoke({"stage": stage}, config={"recursion_limit": 8})
