"""Approval routes: list approval requests and approve / reject them.

Deciding an approval resumes the paused agent workflow from its checkpoint.
The requesting user can decide their own requests; admins and operators can
decide anyone's.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.agents.runner import collect, resume_run
from backend.app.api.dependencies import get_current_user, get_db
from backend.app.database.models import ApprovalRequest, User
from backend.app.schemas.execution import (
    ApprovalDecision,
    ApprovalListResponse,
    ApprovalRequestResponse,
)
from backend.app.security.rate_limit import limit_agent_runs

router = APIRouter(prefix="/api/v1/approvals", tags=["approvals"])

REVIEWER_ROLES = {"admin", "operator"}


def _visible(user: User):
    query = select(ApprovalRequest)
    if user.role not in REVIEWER_ROLES:
        query = query.where(ApprovalRequest.user_id == user.id)
    return query


@router.get("", response_model=ApprovalListResponse)
async def list_approvals(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    status_filter: str | None = None,
    skip: int = 0,
    limit: int = 50,
) -> dict[str, Any]:
    query = _visible(user)
    if status_filter:
        query = query.where(ApprovalRequest.status == status_filter)
    total = (await db.execute(select(func.count()).select_from(query.subquery()))).scalar() or 0
    rows = (await db.execute(
        query.order_by(ApprovalRequest.created_at.desc()).offset(skip).limit(limit)
    )).scalars().all()
    return {"items": rows, "total": total}


@router.post("/{approval_id}", dependencies=[Depends(limit_agent_runs)])
async def decide_approval(
    approval_id: uuid.UUID,
    decision: ApprovalDecision,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Approve or reject a pending action, then resume the paused workflow."""
    approval = (await db.execute(
        _visible(user).where(ApprovalRequest.id == approval_id)
    )).scalar_one_or_none()
    if approval is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Approval request not found")
    if approval.status != "pending":
        raise HTTPException(status.HTTP_409_CONFLICT, f"Approval already {approval.status}")

    approval.status = "approved" if decision.approved else "rejected"
    approval.reason = decision.reason
    approval.decided_by = user.id
    approval.decided_at = datetime.now(UTC)
    await db.commit()  # the resumed graph reads this decision from the database
    await db.refresh(approval)

    outcome = await collect(resume_run(user, approval.execution_id, approval.id))
    return {
        "approval": ApprovalRequestResponse.model_validate(approval).model_dump(mode="json"),
        "outcome": outcome,
    }
