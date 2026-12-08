"""Pydantic schemas for executions, events, and approvals."""

from __future__ import annotations

import uuid
from typing import Any

from pydantic import BaseModel, ConfigDict, computed_field

from backend.app.schemas.common import UTCDateTime

# ── Execution schemas ────────────────────────────────────────────────────────


class ExecutionResponse(BaseModel):
    """Agent workflow execution record."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    conversation_id: uuid.UUID | None = None
    status: str
    input_query: str
    task_plan: dict[str, Any] | None = None
    result: str | None = None
    error_message: str | None = None
    total_steps: int
    completed_steps: int
    token_usage: dict[str, Any] | None = None
    started_at: UTCDateTime
    completed_at: UTCDateTime | None = None


class ExecutionListResponse(BaseModel):
    items: list[ExecutionResponse]
    total: int


class ExecutionEventResponse(BaseModel):
    """A trace event within an execution workflow."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    execution_id: uuid.UUID
    event_type: str
    node_name: str | None = None
    data: dict[str, Any] | None = None
    duration_ms: float | None = None
    timestamp: UTCDateTime


class ExecutionDetailResponse(ExecutionResponse):
    """Execution with its events."""

    events: list[ExecutionEventResponse] = []


# ── Approval schemas ─────────────────────────────────────────────────────────


class ApprovalRequestResponse(BaseModel):
    """A pending or resolved human-approval request."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    execution_id: uuid.UUID
    user_id: uuid.UUID
    tool_name: str
    tool_arguments: dict[str, Any]
    action_hash: str
    status: str
    reason: str | None = None
    decided_by: uuid.UUID | None = None
    decided_at: UTCDateTime | None = None
    created_at: UTCDateTime

    @computed_field  # type: ignore[prop-decorator]
    @property
    def risk(self) -> str:
        from backend.app.security.policies import PolicyEngine

        policy = PolicyEngine().get_policy(self.tool_name)
        return policy.risk.value if policy else "critical"


class ApprovalListResponse(BaseModel):
    items: list[ApprovalRequestResponse]
    total: int


class ApprovalDecision(BaseModel):
    """User decision on an approval request."""

    approved: bool
    reason: str | None = None
