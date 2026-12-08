"""Tools: run the calls the guard cleared, via MCP, and report every outcome.

Every requested call gets a ToolMessage back (in the original order), including
denied and rejected ones, so the model always knows what happened.
"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import UTC, datetime
from typing import Any

from langchain_core.messages import ToolMessage
from langchain_core.runnables import RunnableConfig

from backend.app.agents.state import AgentState, run_context
from backend.app.database.connection import async_session_factory
from backend.app.database.models import ToolExecution
from backend.app.mcp.client_manager import INJECTED_PARAMS, get_mcp_manager

logger = logging.getLogger(__name__)

MAX_RESULT_CHARS = 8000


def _to_text(value: Any) -> str:
    text = value if isinstance(value, str) else json.dumps(value, default=str, ensure_ascii=False)
    return text if len(text) <= MAX_RESULT_CHARS else text[:MAX_RESULT_CHARS] + " …[truncated]"


async def tools_node(state: AgentState, config: RunnableConfig) -> dict[str, Any]:
    ctx = run_context(config)
    manager = get_mcp_manager()
    messages: list[ToolMessage] = []
    results: list[dict[str, Any]] = []
    records: list[ToolExecution] = []

    for call in state.get("pending_calls", []):
        if call["status"] != "run":
            messages.append(ToolMessage(
                content=json.dumps({"error": call.get("note") or call["status"]}),
                tool_call_id=call["id"], name=call["name"], status="error"))
            results.append({"tool_name": call["name"], "status": call["status"],
                            "arguments": call["args"], "error": call.get("note")})
            continue

        tool = manager.get_tool(call["name"])
        arguments = dict(call["args"])
        if tool is not None:
            accepted = (tool.input_schema or {}).get("properties", {})
            for param in INJECTED_PARAMS:  # identity comes from the session, not the model
                if param in accepted:
                    arguments[param] = ctx[param]

        result = await manager.call_tool(call["name"], arguments)
        payload = result.result if result.success else {"error": result.error}
        messages.append(ToolMessage(content=_to_text(payload), tool_call_id=call["id"],
                                    name=call["name"],
                                    status="success" if result.success else "error"))
        results.append({
            "tool_name": call["name"],
            "server_name": tool.server_name if tool else None,
            "status": "success" if result.success else "error",
            "arguments": call["args"],
            "approved_by_human": call.get("approved_by_human", False),
            "result": payload,
            "duration_ms": round(result.duration_ms or 0, 1),
        })
        records.append(ToolExecution(
            execution_id=uuid.UUID(ctx["execution_id"]),
            tool_name=call["name"],
            server_name=tool.server_name if tool else None,
            input_args=call["args"],
            output_data=payload if isinstance(payload, dict) else {"value": payload},
            status="success" if result.success else "error",
            error_message=None if result.success else result.error,
            duration_ms=result.duration_ms,
            completed_at=datetime.now(UTC),
        ))

    if records:
        async with async_session_factory() as session:
            session.add_all(records)
            await session.commit()

    return {
        "messages": messages,
        "tool_results": results,
        "pending_calls": [],
        "tool_rounds": state.get("tool_rounds", 0) + 1,
    }
