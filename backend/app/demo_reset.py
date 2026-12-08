"""Periodic clean-up of a public demo.

Visitors share the demo accounts, so whatever one of them types, uploads or generates
would otherwise be shown to the next. Every ``DEMO_RESET_HOURS`` this removes the demo
accounts' conversations, runs, approvals, uploaded documents (the seeded sample documents
stay) and generated reports, returning the demo to its freshly seeded state.
"""

from __future__ import annotations

import asyncio
import logging
import shutil
from pathlib import Path
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.config import PROJECT_ROOT, get_settings
from backend.app.database.models import (
    ApprovalRequest,
    Conversation,
    Document,
    DocumentChunk,
    Execution,
    ExecutionEvent,
    Message,
    ToolExecution,
    User,
)
from backend.app.security.demo import DEMO_BY_USERNAME

logger = logging.getLogger(__name__)

SAMPLE_DOCS = PROJECT_ROOT / "sample_docs"


def _sample_doc_names() -> set[str]:
    return {p.name for p in SAMPLE_DOCS.glob("*.md")}


async def reset_demo_activity(session: AsyncSession, checkpointer: Any = None) -> dict[str, int]:
    """Delete everything the demo accounts did. Does not commit."""
    user_ids = list((await session.execute(
        select(User.id).where(User.username.in_(DEMO_BY_USERNAME))
    )).scalars())
    if not user_ids:
        return {}

    execution_ids = list((await session.execute(
        select(Execution.id).where(Execution.user_id.in_(user_ids))
    )).scalars())
    conversation_ids = select(Conversation.id).where(Conversation.user_id.in_(user_ids))
    extra_docs = (await session.execute(
        select(Document).where(Document.uploaded_by.in_(user_ids),
                               Document.filename.not_in(_sample_doc_names()))
    )).scalars().all()
    doc_ids = [d.id for d in extra_docs]

    # Explicit order: SQLite does not enforce ON DELETE CASCADE by default.
    if execution_ids:
        for model in (ToolExecution, ApprovalRequest, ExecutionEvent):
            await session.execute(delete(model).where(model.execution_id.in_(execution_ids)))
        await session.execute(delete(Execution).where(Execution.id.in_(execution_ids)))
    await session.execute(delete(Message).where(Message.conversation_id.in_(conversation_ids)))
    deleted_conversations = (await session.execute(
        delete(Conversation).where(Conversation.user_id.in_(user_ids))
    )).rowcount
    if doc_ids:
        await session.execute(delete(DocumentChunk).where(DocumentChunk.document_id.in_(doc_ids)))
        await session.execute(delete(Document).where(Document.id.in_(doc_ids)))

    for doc in extra_docs:
        Path(doc.file_path).unlink(missing_ok=True)
    generated = Path(get_settings().GENERATED_DIR)
    if generated.is_dir():
        shutil.rmtree(generated, ignore_errors=True)
        generated.mkdir(parents=True, exist_ok=True)

    if checkpointer is not None:
        for execution_id in execution_ids:
            try:
                await checkpointer.adelete_thread(str(execution_id))
            except Exception:  # a missing thread is fine
                logger.debug("No checkpoint for %s", execution_id)

    return {"executions": len(execution_ids), "conversations": deleted_conversations or 0,
            "documents": len(doc_ids)}


async def reset_loop(session_factory, checkpointer: Any, hours: float) -> None:
    """Reset the demo every ``hours`` until cancelled."""
    while True:
        await asyncio.sleep(hours * 3600)
        try:
            async with session_factory() as session:
                counts = await reset_demo_activity(session, checkpointer)
                await session.commit()
            logger.info("Demo reset: %s", counts)
        except Exception:
            logger.exception("Demo reset failed")
