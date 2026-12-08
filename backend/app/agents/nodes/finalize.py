"""Finalize: extract the answer and keep only citations that point at real sources."""

from __future__ import annotations

import logging
from typing import Any

from backend.app.agents.llm import message_text
from backend.app.agents.state import AgentState
from backend.app.rag.citations import CitationManager

logger = logging.getLogger(__name__)


async def finalize_node(state: AgentState) -> dict[str, Any]:
    answer = message_text(state["messages"][-1].content).strip() or (
        "I could not produce an answer for that request."
    )
    sources = state.get("sources", [])
    if not sources:
        return {"final_response": answer, "citations": []}

    check = CitationManager().validate_citations(answer, sources)
    if check["invalid_citations"]:
        logger.warning("Model cited sources that do not exist: %s", check["invalid_citations"])
    cited = set(check["valid_citations"])
    citations = [s for s in sources if s["ref"] in cited]
    return {"final_response": answer, "citations": citations}
