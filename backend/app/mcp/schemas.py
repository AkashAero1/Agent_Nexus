"""Pydantic models for MCP protocol communication."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ToolDefinition(BaseModel):
    """Schema for a tool discovered from an MCP server."""

    name: str
    description: str | None = None
    input_schema: dict[str, Any] = Field(default_factory=dict)
    server_name: str | None = None


class ToolCall(BaseModel):
    """A request to invoke a tool."""

    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    server_name: str | None = None


class ToolResult(BaseModel):
    """Result returned from a tool invocation."""

    name: str
    success: bool
    result: Any = None
    error: str | None = None
    duration_ms: float | None = None


class ServerConfig(BaseModel):
    """Configuration for an MCP server connection."""

    name: str
    url: str
    server_type: str  # knowledge, utility, document, data
    enabled: bool = True
    timeout_seconds: int = 30


class DiscoveryResult(BaseModel):
    """Result of tool discovery from a server."""

    server_name: str
    server_url: str
    tools: list[ToolDefinition] = []
    success: bool = True
    error: str | None = None
