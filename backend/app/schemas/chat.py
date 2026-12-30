"""Pydantic schemas for chat and conversation endpoints."""

from __future__ import annotations

import uuid
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from backend.app.schemas.common import UTCDateTime


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=10000)
    conversation_id: uuid.UUID | None = None
    stream: bool = True
    model_override: str | None = None


class MessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    conversation_id: uuid.UUID
    role: str
    content: str
    metadata: dict[str, Any] | None = Field(None, alias="metadata_")
    created_at: UTCDateTime


class ConversationSummary(BaseModel):
    """A conversation without its messages (they are not loaded for list views)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    title: str | None = None
    metadata: dict[str, Any] | None = Field(None, alias="metadata_")
    created_at: UTCDateTime
    updated_at: UTCDateTime


class ConversationResponse(ConversationSummary):
    messages: list[MessageResponse] | None = None
    # True while an agent run in this conversation is still working on an answer
    # (e.g. the user closed the chat and came back before it finished).
    running: bool = False


class ConversationListResponse(BaseModel):
    items: list[ConversationSummary]
    total: int


class ChatResponse(BaseModel):
    conversation_id: uuid.UUID
    message_id: uuid.UUID
    execution_id: uuid.UUID
    content: str
    citations: list[dict[str, Any]] | None = None
    tools_used: list[str] | None = None
