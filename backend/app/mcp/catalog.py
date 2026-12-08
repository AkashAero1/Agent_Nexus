"""Persist the discovered MCP tool catalogue so the dashboard can show it."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.app.database.models import MCPServer, MCPTool
from backend.app.mcp.client_manager import MCPClientManager
from backend.app.security.policies import PolicyEngine


async def sync_catalog(session: AsyncSession, manager: MCPClientManager) -> None:
    """Upsert servers and tools from the latest discovery run."""
    engine = PolicyEngine()
    existing = {
        s.name: s
        for s in (
            await session.execute(select(MCPServer).options(selectinload(MCPServer.tools)))
        ).scalars()
    }

    for state in manager.servers.values():
        row = existing.get(state.name)
        if row is None:
            row = MCPServer(name=state.name, url=state.url, server_type=state.server_type)
            row.tools = []
            session.add(row)
        row.url = state.url
        row.is_active = state.connected
        row.metadata_ = {"error": state.error} if state.error else None
        if state.connected:
            row.last_connected_at = state.last_connected_at

        if not state.connected:
            continue  # keep the last known tools of a server that is down

        tools_by_name = {t.name: t for t in row.tools}
        seen = set()
        for tool in state.tools:
            seen.add(tool.name)
            policy = engine.get_policy(tool.name)
            db_tool = tools_by_name.get(tool.name)
            if db_tool is None:
                db_tool = MCPTool(name=tool.name)
                row.tools.append(db_tool)
            db_tool.description = tool.description
            db_tool.input_schema = tool.input_schema
            db_tool.is_enabled = policy is not None
            db_tool.permission_level = policy.permission if policy else "admin"
            db_tool.requires_approval = policy.approval_required if policy else True
            db_tool.metadata_ = {"risk": policy.risk.value if policy else "critical"}
        for name, db_tool in tools_by_name.items():
            if name not in seen:
                row.tools.remove(db_tool)

    await session.flush()
