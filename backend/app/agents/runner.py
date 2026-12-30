"""Run and resume agent workflows, persisting a full execution trace.

Both entry points are async generators of progress events, consumed either by
the SSE endpoint (live streaming) or collected for a plain JSON response.

Event types: start · step · approval_required · final · error
"""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langgraph.types import Command
from sqlalchemy import select

from backend.app.agents.graph import get_graph
from backend.app.agents.llm import message_text
from backend.app.config import get_settings
from backend.app.database.connection import async_session_factory
from backend.app.database.models import (
    Conversation,
    Execution,
    ExecutionEvent,
    Message,
    User,
)

logger = logging.getLogger(__name__)
settings = get_settings()

Event = dict[str, Any]


# ── Helpers ──────────────────────────────────────────────────────────────────


def _config(execution_id: uuid.UUID, user: User) -> dict[str, Any]:
    return {
        "configurable": {
            "thread_id": str(execution_id),
            "execution_id": str(execution_id),
            "user_id": str(user.id),
            "username": user.username,
            "role": user.role,
        },
        "recursion_limit": 50,
    }


def summarize(node: str, update: dict[str, Any]) -> dict[str, Any]:
    """A compact, UI-friendly description of what a node just did."""
    update = update or {}
    if node == "supervisor":
        out = {"intent": update.get("intent"), "plan": update.get("plan", [])}
        if update.get("intent") == "blocked":
            out["guardrail"] = "request blocked"
        return out
    if node == "retrieval":
        sources = update.get("sources", [])
        out = {"passages": len(sources),
               "files": sorted({s.get("filename") for s in sources if s.get("filename")})}
        if update.get("guardrail_flags"):
            out["guardrail"] = "instruction-like text found in a document"
        return out
    if node == "agent":
        msg = (update.get("messages") or [None])[-1]
        calls = getattr(msg, "tool_calls", None) or []
        if calls:
            return {"action": "call_tools",
                    "tools": [{"name": c["name"], "args": c["args"]} for c in calls]}
        return {"action": "answer"}
    if node == "guard":
        return {"verdicts": [{"tool": v["name"], "status": v["status"], "risk": v["risk"],
                              "note": v.get("note")} for v in update.get("pending_calls", [])]}
    if node == "tools":
        return {"results": [{"tool": r["tool_name"], "status": r["status"],
                             "duration_ms": r.get("duration_ms")}
                            for r in update.get("tool_results", [])]}
    if node == "finalize":
        out = {"citations": len(update.get("citations", []))}
        if update.get("guardrail_flags"):
            out["unsupported_claims"] = len(update["guardrail_flags"][0].get("claims", []))
        return out
    return {}


async def _history(conversation_id: uuid.UUID) -> list[BaseMessage]:
    async with async_session_factory() as session:
        rows = (await session.execute(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.desc())
            .limit(settings.AGENT_HISTORY_MESSAGES)
        )).scalars().all()
    history: list[BaseMessage] = []
    for m in reversed(rows):
        if (m.metadata_ or {}).get("status") == "waiting_approval":
            continue
        if m.role == "user":
            history.append(HumanMessage(content=m.content))
        elif m.role == "assistant":
            history.append(AIMessage(content=m.content))
    return history


async def _record(execution_id: uuid.UUID, event_type: str, node: str | None,
                  data: dict[str, Any], duration_ms: float | None = None) -> None:
    async with async_session_factory() as session:
        session.add(ExecutionEvent(execution_id=execution_id, event_type=event_type,
                                   node_name=node, data=data, duration_ms=duration_ms))
        await session.commit()


# ── Core driver ──────────────────────────────────────────────────────────────


# Runs keep going in their own task so a client that disconnects mid-stream (reload,
# closed tab, slow cold start) does not cancel them: the answer is still saved and shows
# up in the conversation. References are kept here until each task ends.
_background: set[asyncio.Task] = set()
_DONE = object()


def _log_failure(task: asyncio.Task) -> None:
    _background.discard(task)
    if not task.cancelled() and task.exception() is not None:
        logger.error("Background agent run failed", exc_info=task.exception())


async def _detached(events: AsyncIterator[Event]) -> AsyncIterator[Event]:
    """Yield ``events`` while they are produced by an independent task."""
    queue: asyncio.Queue[Any] = asyncio.Queue()

    async def pump() -> None:
        try:
            async for event in events:
                queue.put_nowait(event)
        finally:
            queue.put_nowait(_DONE)

    task = asyncio.create_task(pump())
    _background.add(task)
    task.add_done_callback(_log_failure)
    while (event := await queue.get()) is not _DONE:
        yield event
    await task


async def wait_for_background_runs() -> None:
    """Let in-flight runs finish (tests, graceful shutdown)."""
    while _background:
        await asyncio.gather(*list(_background), return_exceptions=True)


RUNNING_STATUSES = ("started", "executing")
INTERRUPTED_TEXT = ("This answer was interrupted because the server restarted. "
                    "Please ask again.")
FAILED_TEXT = "Sorry, something went wrong while answering. Please try again."


def _failure_message(execution: Execution, text: str, error: str) -> Message | None:
    """An assistant message recording a failed run, so a reopened chat shows what happened
    instead of a question with no answer. The raw error stays in the execution and logs."""
    if execution.conversation_id is None:
        return None
    return Message(conversation_id=execution.conversation_id, role="assistant", content=text,
                   metadata_={"execution_id": str(execution.id), "status": "failed",
                              "error": error[:300]})


async def mark_interrupted_runs() -> int:
    """Runs left mid-flight by a restart can never finish: record that, and tell the user
    in the chat. Runs paused for approval are kept; they resume from their checkpoint."""
    async with async_session_factory() as session:
        stale = (await session.execute(
            select(Execution).where(Execution.status.in_(RUNNING_STATUSES))
        )).scalars().all()
        for execution in stale:
            execution.status = "failed"
            execution.error_message = "Interrupted by a server restart"
            execution.completed_at = datetime.now(UTC)
            if msg := _failure_message(execution, INTERRUPTED_TEXT, execution.error_message):
                session.add(msg)
        await session.commit()
    return len(stale)


async def _drive(graph_input: Any, execution_id: uuid.UUID, user: User) -> AsyncIterator[Event]:
    graph = get_graph()
    config = _config(execution_id, user)
    last = time.perf_counter()
    interrupt_payload: dict[str, Any] | None = None
    steps = 0

    try:
        async for chunk in graph.astream(graph_input, config, stream_mode="updates"):
            now = time.perf_counter()
            duration = round((now - last) * 1000, 1)
            last = now
            for node, update in chunk.items():
                if node == "__interrupt__":
                    interrupt_payload = update[0].value
                    continue
                steps += 1
                summary = summarize(node, update)
                await _record(execution_id, "node_completed", node, summary, duration)
                if node == "supervisor":
                    async with async_session_factory() as session:
                        execution = await session.get(Execution, execution_id)
                        execution.task_plan = {**(execution.task_plan or {}), **summary}
                        execution.status = "executing"
                        await session.commit()
                yield {"type": "step", "node": node, "summary": summary, "duration_ms": duration}
    except Exception as exc:
        logger.exception("Agent run failed")
        await _finish(execution_id, "failed", error=str(exc))
        yield {"type": "error", "execution_id": str(execution_id), "message": str(exc)}
        return

    if interrupt_payload is not None:
        yield await _pause(execution_id, interrupt_payload, steps)
        return

    state = (await graph.aget_state(config)).values
    yield await _complete(execution_id, state, steps)


async def _pause(execution_id: uuid.UUID, payload: dict[str, Any], steps: int) -> Event:
    await _record(execution_id, "approval_requested", "guard", payload)
    text = (f"⏸ Waiting for approval to run `{payload['tool_name']}` "
            f"(risk: {payload['risk']}). Approve or reject it on the Approvals page.")
    async with async_session_factory() as session:
        execution = await session.get(Execution, execution_id)
        execution.status = "waiting_approval"
        execution.completed_steps += steps
        msg = Message(conversation_id=execution.conversation_id, role="assistant", content=text,
                      metadata_={"execution_id": str(execution_id), "status": "waiting_approval",
                                 "approval": payload})
        session.add(msg)
        await session.commit()
        return {"type": "approval_required", "execution_id": str(execution_id),
                "conversation_id": str(execution.conversation_id),
                "message_id": str(msg.id), "content": text, "approval": payload}


async def _complete(execution_id: uuid.UUID, state: dict[str, Any], steps: int) -> Event:
    answer = state.get("final_response") or message_text(state["messages"][-1].content)
    citations = state.get("citations", [])
    tool_results = state.get("tool_results", [])
    tools_used = list(dict.fromkeys(r["tool_name"] for r in tool_results
                                    if r["status"] == "success"))
    async with async_session_factory() as session:
        execution = await session.get(Execution, execution_id)
        execution.status = "completed"
        execution.result = answer
        execution.completed_steps += steps
        execution.total_steps = execution.completed_steps
        execution.completed_at = datetime.now(UTC)
        msg = Message(
            conversation_id=execution.conversation_id, role="assistant", content=answer,
            metadata_={"execution_id": str(execution_id), "status": "completed",
                       "intent": state.get("intent"), "citations": citations,
                       "tools_used": tools_used, "tool_results": _slim(tool_results),
                       "guardrails": state.get("guardrail_flags", [])},
        )
        session.add(msg)
        conversation = await session.get(Conversation, execution.conversation_id)
        conversation.updated_at = datetime.now(UTC)
        await session.commit()
        return {"type": "final", "status": "completed", "execution_id": str(execution_id),
                "conversation_id": str(execution.conversation_id), "message_id": str(msg.id),
                "content": answer, "citations": citations, "tools_used": tools_used,
                "intent": state.get("intent")}


def _slim(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{k: v for k, v in r.items() if k != "result"} for r in results]


async def _finish(execution_id: uuid.UUID, status: str, error: str | None = None) -> None:
    async with async_session_factory() as session:
        execution = await session.get(Execution, execution_id)
        execution.status = status
        execution.error_message = error
        execution.completed_at = datetime.now(UTC)
        if status == "failed" and (msg := _failure_message(execution, FAILED_TEXT, error or "")):
            session.add(msg)
        await session.commit()


# ── Public API ───────────────────────────────────────────────────────────────


async def start_run(user: User, message: str,
                    conversation_id: uuid.UUID | None = None) -> AsyncIterator[Event]:
    """Start a new agent run for ``message`` in a (new or existing) conversation."""
    async with async_session_factory() as session:
        if conversation_id is None:
            conversation = Conversation(user_id=user.id, title=message[:80])
            session.add(conversation)
            await session.flush()
            conversation_id = conversation.id
        history = await _history(conversation_id)
        session.add(Message(conversation_id=conversation_id, role="user", content=message))
        execution = Execution(user_id=user.id, conversation_id=conversation_id,
                              input_query=message, status="started")
        session.add(execution)
        await session.commit()
        execution_id = execution.id

    yield {"type": "start", "execution_id": str(execution_id),
           "conversation_id": str(conversation_id)}

    graph_input = {"messages": [*history, HumanMessage(content=message)], "user_query": message,
                   "tool_rounds": 0, "tool_results": [], "sources": [], "context": "",
                   "guardrail_flags": []}
    async for event in _detached(_drive(graph_input, execution_id, user)):
        yield event


async def resume_run(user: User, execution_id: uuid.UUID,
                     approval_id: uuid.UUID) -> AsyncIterator[Event]:
    """Resume a paused run after a human decided on ``approval_id``."""
    async with async_session_factory() as session:
        execution = await session.get(Execution, execution_id)
        owner = await session.get(User, execution.user_id)
        execution.status = "executing"
        await session.commit()
    await _record(execution_id, "approval_decided", "guard", {"approval_id": str(approval_id)})
    resume = Command(resume={"approval_id": str(approval_id)})
    async for event in _detached(_drive(resume, execution_id, owner)):
        yield event


async def collect(events: AsyncIterator[Event]) -> Event:
    """Drain an event stream and return its last event (final / approval / error)."""
    last: Event = {}
    async for event in events:
        last = event
    return last
