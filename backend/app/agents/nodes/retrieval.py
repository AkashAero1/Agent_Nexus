"""Retrieval: hybrid search over the documents the signed-in user may read."""

from __future__ import annotations

import logging
import uuid
from typing import Any

from langchain_core.runnables import RunnableConfig

from backend.app.agents.state import AgentState, run_context
from backend.app.database.connection import async_session_factory
from backend.app.rag import service as rag
from backend.app.rag.context_builder import ContextBuilder

logger = logging.getLogger(__name__)


async def retrieval_node(state: AgentState, config: RunnableConfig) -> dict[str, Any]:
    ctx = run_context(config)
    user_id = uuid.UUID(ctx["user_id"])
    try:
        async with async_session_factory() as session:
            hits = await rag.search(session, state["user_query"], user_id, top_k=5,
                                    role=ctx.get("role"))
    except Exception as exc:
        logger.exception("Retrieval failed")
        return {"context": "", "sources": [], "tool_results": [
            {"tool_name": "retrieval", "status": "error", "error": str(exc)}]}

    built = ContextBuilder(max_context_tokens=3000).build(hits)
    for source, hit in zip(built["sources"], hits, strict=False):
        source["snippet"] = hit["content"][:300]
    return {"context": built["context"], "sources": built["sources"]}
