"""Audit logger: persist security and action events to the database."""

from __future__ import annotations

import logging
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.database.models import ExecutionEvent

logger = logging.getLogger(__name__)


class AuditLogger:
    """Log security-relevant events to the database for auditing.

    Events: approvals, denials, tool executions, permission checks,
    authentication attempts.
    """

    async def log_event(
        self,
        session: AsyncSession,
        execution_id: uuid.UUID,
        event_type: str,
        data: dict[str, Any] | None = None,
        node_name: str | None = None,
    ) -> None:
        """Persist an audit event."""
        event = ExecutionEvent(
            execution_id=execution_id,
            event_type=f"audit_{event_type}",
            node_name=node_name,
            data=data,
        )
        session.add(event)
        await session.flush()
        logger.info("Audit: %s | %s", event_type, data)

    async def log_tool_execution(
        self,
        session: AsyncSession,
        execution_id: uuid.UUID,
        tool_name: str,
        user_id: str,
        status: str,
        **extra: Any,
    ) -> None:
        await self.log_event(
            session,
            execution_id,
            "tool_execution",
            {"tool_name": tool_name, "user_id": user_id, "status": status, **extra},
        )

    async def log_approval_decision(
        self,
        session: AsyncSession,
        execution_id: uuid.UUID,
        approval_id: str,
        decision: str,
        decided_by: str,
        tool_name: str,
    ) -> None:
        await self.log_event(
            session,
            execution_id,
            "approval_decision",
            {
                "approval_id": approval_id,
                "decision": decision,
                "decided_by": decided_by,
                "tool_name": tool_name,
            },
        )

    async def log_permission_denied(
        self,
        session: AsyncSession,
        execution_id: uuid.UUID,
        user_id: str,
        tool_name: str,
        reason: str,
    ) -> None:
        await self.log_event(
            session,
            execution_id,
            "permission_denied",
            {
                "user_id": user_id,
                "tool_name": tool_name,
                "reason": reason,
            },
        )
