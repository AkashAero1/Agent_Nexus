"""Finalize: extract the answer, keep only citations that point at real sources, and
check that cited sentences are actually supported by those sources (grounding guardrail)."""

from __future__ import annotations

import logging
from typing import Any

from backend.app.agents.llm import message_text
from backend.app.agents.state import AgentState
from backend.app.rag.citations import CitationManager
from backend.app.security.guardrails import (
    grounding_warning,
    passages_by_ref,
    unsupported_claims,
)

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

    update: dict[str, Any] = {"citations": citations}
    problems = unsupported_claims(answer, passages_by_ref(state.get("context", "")))
    if problems:
        logger.warning("Cited claims not supported by their sources: %s", problems)
        answer += grounding_warning(problems)
        update["guardrail_flags"] = [{"type": "unsupported_claims", "claims": problems}]
    update["final_response"] = answer
    return update
