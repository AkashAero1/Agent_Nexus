"""Supervisor: classify the request and draft a short plan (one LLM call)."""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from backend.app.agents.llm import get_llm, load_prompt, message_text, with_fallback
from backend.app.agents.state import AgentState
from backend.app.config import get_settings

logger = logging.getLogger(__name__)

INTENTS = {"direct_answer", "knowledge", "tools", "mixed"}


def parse_decision(raw: str) -> dict[str, Any]:
    """Extract the JSON object from the model's reply (tolerates code fences / prose)."""
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if not match:
        raise ValueError(f"No JSON object in supervisor reply: {raw[:200]!r}")
    data = json.loads(match.group(0))
    intent = data.get("intent")
    if intent not in INTENTS:
        raise ValueError(f"Unknown intent {intent!r}")
    plan = [str(step) for step in data.get("plan", []) if str(step).strip()][:4]
    return {"intent": intent, "reasoning": str(data.get("reasoning", "")), "plan": plan}


async def supervisor_node(state: AgentState) -> dict[str, Any]:
    query = state["user_query"]
    # Give the classifier the previous turn so follow-ups ("and for 2024?") make sense.
    recent = [m for m in state.get("messages", [])[:-1] if m.type in ("human", "ai")][-2:]
    history = "\n".join(f"{m.type}: {message_text(m.content)[:400]}" for m in recent)
    prompt = f"Recent conversation:\n{history}\n\nLatest request: {query}" if history else query

    try:
        # A light model classifies; if it fails, the main model takes over.
        settings = get_settings()
        light = settings.SUPERVISOR_MODEL
        model = with_fallback(get_llm(temperature=0, model=light or None), lambda m: m,
                              temperature=0,
                              fallback_model=settings.LLM_MODEL if light else None)
        reply = await model.ainvoke(
            [SystemMessage(content=load_prompt("supervisor")), HumanMessage(content=prompt)]
        )
        decision = parse_decision(message_text(reply.content))
    except Exception as exc:
        # Degrade gracefully: search documents and allow tools.
        logger.warning("Supervisor fell back to 'mixed': %s", exc)
        decision = {"intent": "mixed", "reasoning": f"fallback ({exc.__class__.__name__})",
                    "plan": ["Search documents", "Use tools if needed", "Answer"]}

    logger.info("Intent=%s plan=%s", decision["intent"], decision["plan"])
    return {"intent": decision["intent"], "plan": decision["plan"]}
