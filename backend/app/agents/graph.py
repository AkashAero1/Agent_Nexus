"""The Agent Nexus LangGraph workflow.

    START → supervisor ─┬─(knowledge / mixed)→ retrieval ─┐
                        ├─(direct / tools)────────────────┴→ agent
                        └─(blocked: refusal)──────────────────────→ finalize
    agent ─(tool calls)→ guard → tools → agent   (loop, bounded by AGENT_MAX_TOOL_ROUNDS)
    agent ─(answer)────→ finalize → END

``guard`` may pause the run with ``interrupt()`` for human approval; the run is
checkpointed and resumes later from exactly that point.
"""

from __future__ import annotations

from typing import Any

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from backend.app.agents.nodes.agent import agent_node
from backend.app.agents.nodes.finalize import finalize_node
from backend.app.agents.nodes.guard import guard_node
from backend.app.agents.nodes.retrieval import retrieval_node
from backend.app.agents.nodes.supervisor import supervisor_node
from backend.app.agents.nodes.tools import tools_node
from backend.app.agents.state import AgentState

NODES = ("supervisor", "retrieval", "agent", "guard", "tools", "finalize")


def route_after_supervisor(state: AgentState) -> str:
    intent = state.get("intent")
    if intent == "blocked":
        return "finalize"
    return "retrieval" if intent in ("knowledge", "mixed") else "agent"


def route_after_agent(state: AgentState) -> str:
    return "guard" if getattr(state["messages"][-1], "tool_calls", None) else "finalize"


def build_graph() -> StateGraph:
    graph = StateGraph(AgentState)
    graph.add_node("supervisor", supervisor_node)
    graph.add_node("retrieval", retrieval_node)
    graph.add_node("agent", agent_node)
    graph.add_node("guard", guard_node)
    graph.add_node("tools", tools_node)
    graph.add_node("finalize", finalize_node)

    graph.add_edge(START, "supervisor")
    graph.add_conditional_edges("supervisor", route_after_supervisor,
                                ["retrieval", "agent", "finalize"])
    graph.add_edge("retrieval", "agent")
    graph.add_conditional_edges("agent", route_after_agent, ["guard", "finalize"])
    graph.add_edge("guard", "tools")
    graph.add_edge("tools", "agent")
    graph.add_edge("finalize", END)
    return graph


_compiled: Any = None


def compile_graph(checkpointer: Any = None) -> Any:
    """Compile with a checkpointer (PostgreSQL in production, memory otherwise)."""
    global _compiled
    _compiled = build_graph().compile(checkpointer=checkpointer or MemorySaver())
    return _compiled


def get_graph() -> Any:
    return _compiled if _compiled is not None else compile_graph()
