"""Execution tracing: record workflow events and node transitions."""

from __future__ import annotations

import logging
import time
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.database.models import Execution, ExecutionEvent

logger = logging.getLogger(__name__)


class ExecutionTracer:
    """Record execution traces for workflow observability.

    Each workflow gets an Execution record. Individual node transitions,
    tool calls, and retrieval events are stored as ExecutionEvents.
    """

    async def create_execution(
        self,
        session: AsyncSession,
        user_id: uuid.UUID,
        input_query: str,
        conversation_id: uuid.UUID | None = None,
    ) -> Execution:
        """Create a new execution record."""
        execution = Execution(
            user_id=user_id,
            conversation_id=conversation_id,
            status="started",
            input_query=input_query,
        )
        session.add(execution)
        await session.flush()
        return execution

    async def record_event(
        self,
        session: AsyncSession,
        execution_id: uuid.UUID,
        event_type: str,
        node_name: str | None = None,
        data: dict[str, Any] | None = None,
        duration_ms: float | None = None,
    ) -> ExecutionEvent:
        """Record a trace event within an execution."""
        event = ExecutionEvent(
            execution_id=execution_id,
            event_type=event_type,
            node_name=node_name,
            data=data,
            duration_ms=duration_ms,
        )
        session.add(event)
        await session.flush()
        return event

    async def complete_execution(
        self,
        session: AsyncSession,
        execution_id: uuid.UUID,
        status: str = "completed",
        result: str | None = None,
        error_message: str | None = None,
        token_usage: dict[str, Any] | None = None,
    ) -> None:
        """Mark an execution as complete or failed."""
        from sqlalchemy import select

        res = await session.execute(select(Execution).where(Execution.id == execution_id))
        execution = res.scalar_one_or_none()
        if execution:
            execution.status = status
            execution.result = result
            execution.error_message = error_message
            execution.token_usage = token_usage
            execution.completed_at = datetime.now(UTC)
            await session.flush()


class NodeTimer:
    """Context manager to time a node execution and record it."""

    def __init__(
        self,
        tracer: ExecutionTracer,
        session: AsyncSession,
        execution_id: uuid.UUID,
        node_name: str,
    ):
        self.tracer = tracer
        self.session = session
        self.execution_id = execution_id
        self.node_name = node_name
        self._start: float = 0

    async def __aenter__(self):
        self._start = time.perf_counter()
        await self.tracer.record_event(
            self.session, self.execution_id, "node_entered", self.node_name
        )
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        duration = (time.perf_counter() - self._start) * 1000
        event_type = "node_exited" if not exc_type else "node_error"
        data = {"error": str(exc_val)} if exc_val else None
        await self.tracer.record_event(
            self.session,
            self.execution_id,
            event_type,
            self.node_name,
            data=data,
            duration_ms=duration,
        )
