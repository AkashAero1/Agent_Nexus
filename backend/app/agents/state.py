"""Typed state passed between the nodes of the agent graph."""

from __future__ import annotations

import operator
from typing import Annotated, Any, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages


class AgentState(TypedDict, total=False):
    # Conversation so far (history + this turn's user, AI and tool messages)
    messages: Annotated[list[AnyMessage], add_messages]
    user_query: str

    # Supervisor
    intent: str  # direct_answer | knowledge | tools | mixed
    plan: list[str]

    # Retrieval
    context: str
    sources: list[dict[str, Any]]

    # Tool loop
    tool_rounds: int
    pending_calls: list[dict[str, Any]]  # guard's verdict for each requested call
    tool_results: Annotated[list[dict[str, Any]], operator.add]

    # Output
    final_response: str
    citations: list[dict[str, Any]]


def run_context(config: dict[str, Any]) -> dict[str, Any]:
    """Per-run identity passed through ``config["configurable"]`` (never via the model)."""
    return config.get("configurable", {})
