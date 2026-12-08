"""Knowledge MCP server — hybrid search over the user's uploaded documents.

Every tool takes a ``user_id`` argument.  The agent never lets the model fill
it in: the tool runner injects the signed-in user's id server-side and hides
the parameter from the model, so one user can never search another's files.
"""

from __future__ import annotations

import uuid
from typing import Any

from fastmcp import FastMCP
from sqlalchemy import select

from backend.app.database.connection import async_session_factory
from backend.app.database.models import Document
from backend.app.rag import service as rag

mcp = FastMCP("knowledge-server", instructions="Search the user's private document library.")


@mcp.tool()
async def search_knowledge(query: str, user_id: str, top_k: int = 5) -> dict[str, Any]:
    """Search uploaded documents (hybrid vector + keyword search with re-ranking).

    Args:
        query: What to look for, phrased as a search query.
        user_id: Owner of the documents (injected by the platform).
        top_k: Number of passages to return (1-10).
    """
    top_k = max(1, min(int(top_k), 10))
    async with async_session_factory() as session:
        hits = await rag.search(session, query, uuid.UUID(user_id), top_k=top_k)
    return {
        "query": query,
        "results": [
            {
                "filename": h["filename"],
                "page_number": h.get("page_number"),
                "section": h.get("section_header"),
                "content": h["content"],
                "score": round(float(h.get("rerank_score", h.get("rrf_score", 0.0))), 4),
            }
            for h in hits
        ],
    }


@mcp.tool()
async def list_documents(user_id: str) -> dict[str, Any]:
    """List the documents in the user's knowledge base.

    Args:
        user_id: Owner of the documents (injected by the platform).
    """
    async with async_session_factory() as session:
        result = await session.execute(
            select(Document)
            .where(Document.uploaded_by == uuid.UUID(user_id))
            .order_by(Document.created_at.desc())
        )
        docs = result.scalars().all()
    return {
        "documents": [
            {"filename": d.filename, "status": d.status, "pages": d.page_count,
             "chunks": d.chunk_count}
            for d in docs
        ]
    }


if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="0.0.0.0", port=8100)
