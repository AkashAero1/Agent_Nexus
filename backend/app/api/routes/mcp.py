"""MCP server and tool routes: list servers, list discovered tools."""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.app.api.dependencies import get_current_user, get_db, require_admin
from backend.app.database.models import MCPServer, MCPTool, User
from backend.app.mcp.catalog import sync_catalog
from backend.app.mcp.client_manager import get_mcp_manager
from backend.app.schemas.tools import (
    MCPServerListResponse,
    MCPServerResponse,
    MCPToolListResponse,
    MCPToolResponse,
)

router = APIRouter(prefix="/api/v1/mcp", tags=["mcp"])


@router.get("/servers", response_model=MCPServerListResponse)
async def list_servers(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """List all configured MCP servers and their status."""
    count_result = await db.execute(select(func.count()).select_from(MCPServer))
    total = count_result.scalar() or 0

    result = await db.execute(
        select(MCPServer).options(selectinload(MCPServer.tools)).order_by(MCPServer.name)
    )
    servers = result.scalars().all()

    items = []
    for server in servers:
        server_dict = {
            "id": server.id,
            "name": server.name,
            "url": server.url,
            "server_type": server.server_type,
            "is_active": server.is_active,
            "last_connected_at": server.last_connected_at,
            "metadata_": server.metadata_,
            "created_at": server.created_at,
            "tool_count": len(server.tools) if server.tools else 0,
        }
        items.append(MCPServerResponse(**server_dict))

    return {"items": items, "total": total}


@router.get("/servers/{server_id}", response_model=MCPServerResponse)
async def get_server(
    server_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Get details for a specific MCP server."""
    result = await db.execute(
        select(MCPServer).options(selectinload(MCPServer.tools)).where(MCPServer.id == server_id)
    )
    server = result.scalar_one_or_none()

    if not server:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="MCP server not found",
        )

    return {
        "id": server.id,
        "name": server.name,
        "url": server.url,
        "server_type": server.server_type,
        "is_active": server.is_active,
        "last_connected_at": server.last_connected_at,
        "metadata_": server.metadata_,
        "created_at": server.created_at,
        "tool_count": len(server.tools) if server.tools else 0,
    }


@router.get("/tools", response_model=MCPToolListResponse)
async def list_tools(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    server_id: uuid.UUID | None = None,
    enabled_only: bool = True,
) -> dict[str, Any]:
    """List discovered tools, optionally filtered by server."""
    query = select(MCPTool)

    if server_id:
        query = query.where(MCPTool.server_id == server_id)
    if enabled_only:
        query = query.where(MCPTool.is_enabled == True)  # noqa: E712

    count_query = select(func.count()).select_from(query.subquery())
    count_result = await db.execute(count_query)
    total = count_result.scalar() or 0

    result = await db.execute(query.order_by(MCPTool.name))
    tools = result.scalars().all()

    return {"items": tools, "total": total}


@router.get("/tools/{tool_id}", response_model=MCPToolResponse)
async def get_tool(
    tool_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MCPTool:
    """Get details for a specific discovered tool."""
    result = await db.execute(select(MCPTool).where(MCPTool.id == tool_id))
    tool = result.scalar_one_or_none()

    if not tool:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tool not found",
        )
    return tool


@router.post("/refresh", response_model=MCPServerListResponse)
async def refresh_servers(
    current_user: Annotated[User, Depends(require_admin)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Re-run tool discovery on every MCP server (admin only)."""
    manager = get_mcp_manager()
    await manager.refresh()
    await sync_catalog(db, manager)
    await db.commit()
    return await list_servers(current_user, db)
