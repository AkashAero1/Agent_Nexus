"""Pydantic schemas for document endpoints."""

from __future__ import annotations

import uuid
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from backend.app.schemas.common import UTCDateTime


class DocumentUploadResponse(BaseModel):
    """Response after a document upload."""

    id: uuid.UUID
    filename: str
    file_type: str
    file_size_bytes: int
    status: str
    message: str = "Document uploaded successfully"


class DocumentResponse(BaseModel):
    """Full document metadata."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    uploaded_by: uuid.UUID
    filename: str
    file_type: str
    file_size_bytes: int
    title: str | None = None
    author: str | None = None
    page_count: int | None = None
    chunk_count: int = 0
    status: str
    metadata: dict[str, Any] | None = Field(None, alias="metadata_")
    created_at: UTCDateTime
    updated_at: UTCDateTime


class DocumentListResponse(BaseModel):
    """Paginated list of documents."""

    items: list[DocumentResponse]
    total: int


class DocumentChunkResponse(BaseModel):
    """A single document chunk with metadata."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    document_id: uuid.UUID
    chunk_index: int
    content: str
    page_number: int | None = None
    section_header: str | None = None
    token_count: int | None = None
    metadata: dict[str, Any] | None = Field(None, alias="metadata_")
