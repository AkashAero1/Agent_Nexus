"""Execution and trace routes: get execution details and events."""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.app.api.dependencies import get_current_user, get_db
from backend.app.database.models import Execution, ExecutionEvent, User
from backend.app.schemas.execution import (
    ExecutionDetailResponse,
    ExecutionEventResponse,
    ExecutionListResponse,
)

router = APIRouter(prefix="/api/v1/executions", tags=["executions"])


@router.get("", response_model=ExecutionListResponse)
async def list_executions(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    skip: int = 0,
    limit: int = 50,
) -> dict[str, Any]:
    """List execution records for the current user."""
    count_result = await db.execute(
        select(func.count()).select_from(Execution).where(Execution.user_id == current_user.id)
    )
    total = count_result.scalar() or 0

    result = await db.execute(
        select(Execution)
        .where(Execution.user_id == current_user.id)
        .order_by(Execution.started_at.desc())
        .offset(skip)
        .limit(limit)
    )
    executions = result.scalars().all()

    return {"items": executions, "total": total}


@router.get("/{execution_id}", response_model=ExecutionDetailResponse)
async def get_execution(
    execution_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Execution:
    """Get full execution details with trace events."""
    result = await db.execute(
        select(Execution)
        .options(selectinload(Execution.events))
        .where(
            Execution.id == execution_id,
            Execution.user_id == current_user.id,
        )
    )
    execution = result.scalar_one_or_none()

    if not execution:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Execution not found",
        )

    return execution


@router.get("/{execution_id}/events", response_model=list[ExecutionEventResponse])
async def get_execution_events(
    execution_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[ExecutionEvent]:
    """Get trace events for a specific execution."""
    # Verify user owns this execution
    exec_result = await db.execute(
        select(Execution.id).where(
            Execution.id == execution_id,
            Execution.user_id == current_user.id,
        )
    )
    if not exec_result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Execution not found",
        )

    result = await db.execute(
        select(ExecutionEvent)
        .where(ExecutionEvent.execution_id == execution_id)
        .order_by(ExecutionEvent.timestamp)
    )

    return list(result.scalars().all())
