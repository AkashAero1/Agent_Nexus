"""Chat routes: run the agent (JSON or live SSE stream) and browse conversations."""

from __future__ import annotations

import json
import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sse_starlette.sse import EventSourceResponse

from backend.app.agents.runner import RUNNING_STATUSES, collect, start_run
from backend.app.api.dependencies import get_current_user, get_db
from backend.app.database.models import Conversation, Execution, User
from backend.app.schemas.chat import (
    ChatRequest,
    ConversationListResponse,
    ConversationResponse,
)
from backend.app.security.rate_limit import limit_agent_runs

router = APIRouter(prefix="/api/v1", tags=["chat"])


async def _check_conversation(db: AsyncSession, conversation_id: uuid.UUID | None,
                              user: User) -> None:
    if conversation_id is None:
        return
    owner = (await db.execute(
        select(Conversation.user_id).where(Conversation.id == conversation_id)
    )).scalar_one_or_none()
    if owner != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found")


@router.post("/chat", dependencies=[Depends(limit_agent_runs)])
async def chat(
    payload: ChatRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Run the agent to completion (or until it pauses for approval) and return the result."""
    await _check_conversation(db, payload.conversation_id, user)
    result = await collect(start_run(user, payload.message, payload.conversation_id))
    if result.get("type") == "error":
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, result["message"])
    return result


@router.post("/chat/stream", dependencies=[Depends(limit_agent_runs)])
async def chat_stream(
    payload: ChatRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> EventSourceResponse:
    """Run the agent and stream each step as a Server-Sent Event."""
    await _check_conversation(db, payload.conversation_id, user)

    async def events():
        async for event in start_run(user, payload.message, payload.conversation_id):
            yield {"event": event["type"], "data": json.dumps(event, default=str)}

    return EventSourceResponse(events())


@router.get("/conversations", response_model=ConversationListResponse)
async def list_conversations(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    skip: int = 0,
    limit: int = 50,
) -> dict[str, Any]:
    base = select(Conversation).where(Conversation.user_id == user.id)
    total = (await db.execute(select(func.count()).select_from(base.subquery()))).scalar() or 0
    rows = (await db.execute(
        base.order_by(Conversation.updated_at.desc()).offset(skip).limit(limit)
    )).scalars().all()
    return {"items": rows, "total": total}


@router.get("/conversations/{conversation_id}", response_model=ConversationResponse)
async def get_conversation(
    conversation_id: uuid.UUID,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ConversationResponse:
    conversation = (await db.execute(
        select(Conversation)
        .options(selectinload(Conversation.messages))
        .where(Conversation.id == conversation_id, Conversation.user_id == user.id)
    )).scalar_one_or_none()
    if conversation is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found")
    conversation.messages.sort(key=lambda m: m.created_at)
    response = ConversationResponse.model_validate(conversation)
    response.running = (await db.execute(
        select(Execution.id).where(Execution.conversation_id == conversation_id,
                                   Execution.status.in_(RUNNING_STATUSES)).limit(1)
    )).first() is not None
    return response


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation(
    conversation_id: uuid.UUID,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    conversation = (await db.execute(
        select(Conversation).where(Conversation.id == conversation_id,
                                   Conversation.user_id == user.id)
    )).scalar_one_or_none()
    if conversation is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found")
    await db.delete(conversation)

