"""Guard: enforce tool policies and pause for human approval.

For every tool call the model asked for:
- denied by role, data sensitivity
  (e.g. finance queries) or unknown    → not run; the model is told why
- arguments don't match the schema    → not run; the model is told what is wrong
- risky (MEDIUM+)                      → an ApprovalRequest is stored and the graph
                                         pauses with ``interrupt()`` until a human decides
- otherwise                            → cleared to run

After a resume, the decision is read back from the database and the stored
SHA-256 action hash must match the exact tool + arguments, so an approval can
never be reused for a different action.
"""

from __future__ import annotations

import logging
import uuid
from typing import Any

from langchain_core.runnables import RunnableConfig
from langgraph.types import interrupt

from backend.app.agents.state import AgentState, run_context
from backend.app.database.connection import async_session_factory
from backend.app.mcp.client_manager import get_mcp_manager, model_facing_schema
from backend.app.security.approval_service import ApprovalService
from backend.app.security.policies import PolicyEngine
from backend.app.security.validation import validate_arguments

logger = logging.getLogger(__name__)


async def _request_approval(call: dict[str, Any], ctx: dict[str, Any], risk: str) -> dict:
    service = ApprovalService()
    async with async_session_factory() as session:
        approval = await service.get_or_create(
            session,
            execution_id=uuid.UUID(ctx["execution_id"]),
            user_id=uuid.UUID(ctx["user_id"]),
            tool_name=call["name"],
            tool_arguments=call["args"],
        )
        await session.commit()
        approval_id = approval.id

    # Pauses the graph here on first run; returns the resume value afterwards.
    interrupt({
        "approval_id": str(approval_id),
        "tool_name": call["name"],
        "arguments": call["args"],
        "risk": risk,
    })

    async with async_session_factory() as session:
        approval = await service.get_or_create(
            session, uuid.UUID(ctx["execution_id"]), uuid.UUID(ctx["user_id"]),
            call["name"], call["args"],
        )
        valid = await service.validate_approval(session, approval.id, call["name"], call["args"])
        return {"approved": valid, "status": approval.status, "reason": approval.reason}


async def guard_node(state: AgentState, config: RunnableConfig) -> dict[str, Any]:
    ctx = run_context(config)
    engine = PolicyEngine()
    last = state["messages"][-1]

    verdicts: list[dict[str, Any]] = []
    manager = get_mcp_manager()
    for raw_call in last.tool_calls:
        tool = manager.get_tool(raw_call["name"])
        checked = validate_arguments(raw_call["args"], model_facing_schema(tool)) if tool else None
        call = {**raw_call, "args": checked.arguments if checked else raw_call["args"]}
        # Role comes from the signed-in session, never from the model.
        decision = engine.evaluate_call(ctx.get("role", "viewer"), call["name"], call["args"])
        verdict = {"id": call["id"], "name": call["name"], "args": call["args"],
                   "risk": decision.risk.value}

        if not decision.allowed:
            verdict.update(status="denied", note=decision.reason)
        elif tool is None:
            verdict.update(status="invalid", note=f"Tool '{call['name']}' is not available")
        elif not checked.valid:
            verdict.update(status="invalid", note="; ".join(checked.errors))
        elif decision.approval_required:
            outcome = await _request_approval(call, ctx, decision.risk.value)
            if outcome["approved"]:
                verdict.update(status="run", approved_by_human=True)
            else:
                reason = outcome["reason"] or "no reason given"
                verdict.update(status="rejected",
                               note=f"A human reviewer rejected this action ({reason}).")
        else:
            verdict.update(status="run")

        logger.info("Guard: %s → %s", call["name"], verdict["status"])
        verdicts.append(verdict)

    return {"pending_calls": verdicts}
