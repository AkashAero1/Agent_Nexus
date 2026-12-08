"""Approval service: create, manage, and validate approval requests."""

from __future__ import annotations

import hashlib
import json
import logging
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.database.models import ApprovalRequest

logger = logging.getLogger(__name__)


class ApprovalService:
    """Manage human-in-the-loop approval requests.

    Each approval is bound to the exact tool name and arguments
    via a SHA-256 action hash. A changed action cannot reuse
    an old approval.
    """

    @staticmethod
    def compute_action_hash(tool_name: str, arguments: dict[str, Any]) -> str:
        """Compute a SHA-256 hash of the action for binding approval to exact args."""
        canonical = json.dumps(
            {"tool_name": tool_name, "arguments": arguments},
            sort_keys=True,
            separators=(",", ":"),
        )
        return hashlib.sha256(canonical.encode()).hexdigest()

    async def create_approval_request(
        self,
        session: AsyncSession,
        execution_id: uuid.UUID,
        user_id: uuid.UUID,
        tool_name: str,
        tool_arguments: dict[str, Any],
    ) -> ApprovalRequest:
        """Create a pending approval request."""
        action_hash = self.compute_action_hash(tool_name, tool_arguments)

        approval = ApprovalRequest(
            execution_id=execution_id,
            user_id=user_id,
            tool_name=tool_name,
            tool_arguments=tool_arguments,
            action_hash=action_hash,
            status="pending",
        )
        session.add(approval)
        await session.flush()

        logger.info("Approval request created: %s for tool %s", approval.id, tool_name)
        return approval

    async def get_or_create(
        self,
        session: AsyncSession,
        execution_id: uuid.UUID,
        user_id: uuid.UUID,
        tool_name: str,
        tool_arguments: dict[str, Any],
    ) -> ApprovalRequest:
        """Return the approval for this exact action in this execution, creating it once.

        The agent graph re-runs a node when it resumes after an interrupt, so
        creation must be idempotent.
        """
        action_hash = self.compute_action_hash(tool_name, tool_arguments)
        result = await session.execute(
            select(ApprovalRequest).where(
                ApprovalRequest.execution_id == execution_id,
                ApprovalRequest.action_hash == action_hash,
            )
        )
        existing = result.scalars().first()
        if existing is not None:
            return existing
        return await self.create_approval_request(
            session, execution_id, user_id, tool_name, tool_arguments
        )

    async def approve(
        self,
        session: AsyncSession,
        approval_id: uuid.UUID,
        decided_by: uuid.UUID,
        reason: str | None = None,
    ) -> ApprovalRequest | None:
        """Approve a pending request."""
        return await self._decide(session, approval_id, "approved", decided_by, reason)

    async def reject(
        self,
        session: AsyncSession,
        approval_id: uuid.UUID,
        decided_by: uuid.UUID,
        reason: str | None = None,
    ) -> ApprovalRequest | None:
        """Reject a pending request."""
        return await self._decide(session, approval_id, "rejected", decided_by, reason)

    async def _decide(
        self,
        session: AsyncSession,
        approval_id: uuid.UUID,
        status: str,
        decided_by: uuid.UUID,
        reason: str | None,
    ) -> ApprovalRequest | None:
        """Record a decision on an approval request."""
        result = await session.execute(
            select(ApprovalRequest).where(ApprovalRequest.id == approval_id)
        )
        approval = result.scalar_one_or_none()

        if not approval or approval.status != "pending":
            return None

        approval.status = status
        approval.decided_by = decided_by
        approval.decided_at = datetime.now(UTC)
        approval.reason = reason

        await session.flush()
        logger.info("Approval %s %s by %s", approval_id, status, decided_by)
        return approval

    async def validate_approval(
        self,
        session: AsyncSession,
        approval_id: uuid.UUID,
        tool_name: str,
        tool_arguments: dict[str, Any],
    ) -> bool:
        """Validate that an approval matches the exact proposed action.

        Prevents a changed action from reusing an old approval.
        """
        result = await session.execute(
            select(ApprovalRequest).where(ApprovalRequest.id == approval_id)
        )
        approval = result.scalar_one_or_none()

        if not approval or approval.status != "approved":
            return False

        expected_hash = self.compute_action_hash(tool_name, tool_arguments)
        return approval.action_hash == expected_hash
