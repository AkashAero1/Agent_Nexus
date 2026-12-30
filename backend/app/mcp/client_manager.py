"""MCP client manager: discovers and calls tools on several MCP servers.

Uses the official FastMCP client, so it speaks the real Model Context Protocol:
- ``inprocess`` transport: each server runs inside this process (in-memory MCP).
- ``http`` transport: each server is a separate service speaking streamable-HTTP.

Either way the agent only sees ``list_tools`` / ``call_tool`` — it has no idea
where a tool lives, which is the point of MCP.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from functools import lru_cache
from typing import Any

from fastmcp import Client

from backend.app.config import get_settings
from backend.app.mcp.schemas import ToolDefinition, ToolResult

logger = logging.getLogger(__name__)

# Parameters filled in by the platform, never by the model.
INJECTED_PARAMS = ("user_id", "role")


@dataclass
class ServerState:
    name: str
    server_type: str
    url: str
    target: Any  # FastMCP instance (in-process) or URL (http)
    connected: bool = False
    error: str | None = None
    last_connected_at: datetime | None = None
    tools: list[ToolDefinition] = field(default_factory=list)


def _default_servers() -> list[ServerState]:
    from backend.app.mcp.servers import (
        data_server,
        document_server,
        knowledge_server,
        utility_server,
    )

    settings = get_settings()
    specs = [
        ("knowledge", knowledge_server.mcp, settings.MCP_KNOWLEDGE_SERVER_URL),
        ("utility", utility_server.mcp, settings.MCP_UTILITY_SERVER_URL),
        ("document", document_server.mcp, settings.MCP_DOCUMENT_SERVER_URL),
        ("data", data_server.mcp, settings.MCP_DATA_SERVER_URL),
    ]
    http = settings.MCP_TRANSPORT == "http"
    return [
        ServerState(
            name=f"{kind}-server",
            server_type=kind,
            url=url if http else f"inprocess://{kind}-server",
            target=url if http else server,
        )
        for kind, server, url in specs
    ]


def _schema_of(tool: Any) -> dict[str, Any]:
    # MCP SDK v2 renamed inputSchema → input_schema
    return getattr(tool, "input_schema", None) or getattr(tool, "inputSchema", None) or {}


def _result_to_python(result: Any) -> tuple[bool, Any]:
    """Normalise a FastMCP call_tool result to (is_error, python value)."""
    is_error = bool(getattr(result, "is_error", False))
    data = getattr(result, "structured_content", None)
    if isinstance(data, dict) and set(data) == {"result"}:
        data = data["result"]
    if data is None:
        data = getattr(result, "data", None)
    if data is None:
        blocks = getattr(result, "content", result)
        texts = [getattr(b, "text", "") for b in (blocks or []) if getattr(b, "text", None)]
        joined = "\n".join(texts)
        try:
            data = json.loads(joined)
        except (TypeError, ValueError):
            data = joined
    return is_error, data


class MCPClientManager:
    """Keeps the tool catalogue for all configured MCP servers and routes calls."""

    def __init__(self, servers: list[ServerState] | None = None, timeout: float = 30.0) -> None:
        self.servers: dict[str, ServerState] = {
            s.name: s for s in (servers if servers is not None else _default_servers())
        }
        self.timeout = timeout
        self._tool_index: dict[str, ToolDefinition] = {}

    # ── Discovery ────────────────────────────────────────────────────────

    async def _discover(self, server: ServerState) -> None:
        try:
            async with Client(server.target, timeout=self.timeout) as client:
                tools = await client.list_tools()
            server.tools = [
                ToolDefinition(
                    name=t.name,
                    description=(t.description or "").strip(),
                    input_schema=_schema_of(t),
                    server_name=server.name,
                )
                for t in tools
            ]
            server.connected, server.error = True, None
            server.last_connected_at = datetime.now(UTC)
            logger.info("MCP %s: %d tools", server.name, len(server.tools))
        except Exception as exc:  # a dead server must not take the platform down
            server.connected, server.error, server.tools = False, str(exc), []
            logger.warning("MCP %s unavailable: %s", server.name, exc)

    async def refresh(self) -> None:
        """(Re)discover tools on every server concurrently."""
        await asyncio.gather(*(self._discover(s) for s in self.servers.values()))
        self._tool_index = {t.name: t for s in self.servers.values() for t in s.tools}

    @property
    def tools(self) -> list[ToolDefinition]:
        return list(self._tool_index.values())

    def get_tool(self, name: str) -> ToolDefinition | None:
        return self._tool_index.get(name)

    # ── Invocation ───────────────────────────────────────────────────────

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> ToolResult:
        tool = self.get_tool(name)
        if tool is None:
            return ToolResult(name=name, success=False, error=f"Unknown tool '{name}'")
        server = self.servers[tool.server_name]

        started = time.perf_counter()
        try:
            async with Client(server.target, timeout=self.timeout) as client:
                result = await client.call_tool(name, arguments, raise_on_error=False)
            is_error, data = _result_to_python(result)
            elapsed = (time.perf_counter() - started) * 1000
            if is_error:
                return ToolResult(name=name, success=False, error=str(data), duration_ms=elapsed)
            if isinstance(data, dict) and data.get("error"):
                # Tools report validation problems as {"error": "...", ...}
                return ToolResult(name=name, success=False, error=str(data["error"]),
                                  result=data, duration_ms=elapsed)
            return ToolResult(name=name, success=True, result=data, duration_ms=elapsed)
        except Exception as exc:
            elapsed = (time.perf_counter() - started) * 1000
            logger.warning("Tool %s failed: %s", name, exc)
            return ToolResult(name=name, success=False, error=str(exc), duration_ms=elapsed)


@lru_cache
def get_mcp_manager() -> MCPClientManager:
    return MCPClientManager()


def model_facing_schema(tool: ToolDefinition) -> dict[str, Any]:
    """The tool's JSON schema as the LLM sees it: platform-injected params removed."""
    schema = json.loads(json.dumps(tool.input_schema or {"type": "object", "properties": {}}))
    props = schema.get("properties", {})
    for param in INJECTED_PARAMS:
        props.pop(param, None)
    if "required" in schema:
        schema["required"] = [r for r in schema["required"] if r not in INJECTED_PARAMS]
    schema.setdefault("type", "object")
    schema.setdefault("properties", {})
    return schema
