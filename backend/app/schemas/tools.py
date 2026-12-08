"""Pydantic schemas for MCP servers and tools."""

from __future__ import annotations

import uuid
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from backend.app.schemas.common import UTCDateTime


class MCPServerResponse(BaseModel):
    """MCP server connection info."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    url: str
    server_type: str
    is_active: bool
    last_connected_at: UTCDateTime | None = None
    metadata: dict[str, Any] | None = Field(None, alias="metadata_")
    created_at: UTCDateTime
    tool_count: int = 0


class MCPServerListResponse(BaseModel):
    items: list[MCPServerResponse]
    total: int


class MCPToolResponse(BaseModel):
    """Discovered MCP tool metadata."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    server_id: uuid.UUID
    name: str
    description: str | None = None
    input_schema: dict[str, Any] | None = None
    is_enabled: bool
    permission_level: str
    requires_approval: bool
    metadata: dict[str, Any] | None = Field(None, alias="metadata_")
    discovered_at: UTCDateTime


class MCPToolListResponse(BaseModel):
    items: list[MCPToolResponse]
    total: int


class ToolExecutionRequest(BaseModel):
    """Request to execute a tool (for testing)."""

    tool_name: str
    server_name: str | None = None
    arguments: dict[str, Any] = Field(default_factory=dict)


class ToolExecutionResponse(BaseModel):
    """Result of a tool execution."""

    tool_name: str
    server_name: str | None = None
    status: str
    result: Any | None = None
    error: str | None = None
    duration_ms: float | None = None
