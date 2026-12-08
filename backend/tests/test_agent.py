"""End-to-end agent workflows through the HTTP API (scripted LLM, real graph + MCP)."""

from __future__ import annotations

import json
from pathlib import Path

from langchain_core.messages import AIMessage, ToolMessage

from backend.app.config import get_settings

from .conftest import auth, make_user, tool_call
from .test_rag import ingest_sample


def last_tool_payload(messages) -> dict:
    return json.loads([m for m in messages if isinstance(m, ToolMessage)][-1].content)


async def test_direct_answer(client, llm):
    _, token = await make_user()
    llm.script = [AIMessage(content="Hello! How can I help?")]
    r = await client.post("/api/v1/chat", json={"message": "hi"}, headers=auth(token))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["type"] == "final"
    assert body["content"] == "Hello! How can I help?"
    assert body["intent"] == "direct_answer"


async def test_tool_loop_uses_real_data(client, llm):
    _, token = await make_user()
    llm.intent = "tools"

    def answer(messages):
        rows = last_tool_payload(messages)["rows"]
        return AIMessage(content=f"Engineering has {rows[0]['headcount']} people.")

    llm.script = [tool_call("query_database", {"query_id": "department_headcount"}), answer]
    r = await client.post("/api/v1/chat", json={"message": "headcount by department?"},
                          headers=auth(token))
    body = r.json()
    assert body["content"] == "Engineering has 18 people."
    assert body["tools_used"] == ["query_database"]

    trace = (await client.get(f"/api/v1/executions/{body['execution_id']}",
                              headers=auth(token))).json()
    assert trace["status"] == "completed"
    nodes = [e["node_name"] for e in trace["events"]]
    assert nodes == ["supervisor", "agent", "guard", "tools", "agent", "finalize"]


async def test_knowledge_answer_with_validated_citations(client, llm):
    user, token = await make_user()
    await ingest_sample(user, "employee_handbook.md")
    llm.intent = "knowledge"

    def answer(messages):
        system = messages[0].content
        assert "8 unused leave days" in system  # retrieved passage reached the model
        return AIMessage(content="You can carry forward up to 8 days [Source 1]. [Source 9]")

    llm.script = [answer]
    body = (await client.post("/api/v1/chat",
                              json={"message": "How many leave days carry forward?"},
                              headers=auth(token))).json()
    assert body["intent"] == "knowledge"
    assert [c["ref"] for c in body["citations"]] == ["[Source 1]"]  # [Source 9] dropped
    assert body["citations"][0]["filename"] == "employee_handbook.md"


async def test_write_action_pauses_then_runs_after_approval(client, llm):
    _, token = await make_user("user")
    llm.intent = "tools"
    llm.script = [
        tool_call("create_report", {"title": "Headcount", "content": "## Summary\n45 people"}),
        lambda msgs: AIMessage(content=f"Saved as {last_tool_payload(msgs)['filename']}."),
    ]
    paused = (await client.post("/api/v1/chat", json={"message": "write a report"},
                                headers=auth(token))).json()
    assert paused["type"] == "approval_required"
    approval_id = paused["approval"]["approval_id"]
    assert not list(Path(get_settings().GENERATED_DIR).glob("*Headcount*"))  # nothing yet

    pending = (await client.get("/api/v1/approvals?status_filter=pending",
                                headers=auth(token))).json()
    assert approval_id in [a["id"] for a in pending["items"]]

    r = await client.post(f"/api/v1/approvals/{approval_id}", json={"approved": True},
                          headers=auth(token))
    assert r.status_code == 200, r.text
    outcome = r.json()["outcome"]
    assert outcome["type"] == "final"
    assert outcome["content"] == "Saved as Headcount.md."
    assert list(Path(get_settings().GENERATED_DIR).glob("*Headcount.md"))

    again = await client.post(f"/api/v1/approvals/{approval_id}", json={"approved": True},
                              headers=auth(token))
    assert again.status_code == 409  # decisions are final


async def test_rejected_action_never_runs(client, llm):
    _, token = await make_user("user")
    llm.intent = "tools"
    llm.script = [
        tool_call("export_markdown", {"content": "secret", "filename": "rejected_export"}),
        lambda msgs: AIMessage(content=last_tool_payload(msgs)["error"]),
    ]
    paused = (await client.post("/api/v1/chat", json={"message": "export it"},
                                headers=auth(token))).json()
    r = await client.post(f"/api/v1/approvals/{paused['approval']['approval_id']}",
                          json={"approved": False, "reason": "not needed"},
                          headers=auth(token))
    outcome = r.json()["outcome"]
    assert "rejected" in outcome["content"] and "not needed" in outcome["content"]
    assert not list(Path(get_settings().GENERATED_DIR).glob("*rejected_export*"))


async def test_viewer_is_not_offered_write_tools_and_is_denied_anyway(client, llm):
    _, token = await make_user("viewer")
    llm.intent = "tools"
    llm.script = [
        tool_call("create_report", {"title": "x", "content": "y"}),  # model misbehaves
        lambda msgs: AIMessage(content=last_tool_payload(msgs)["error"]),
    ]
    body = (await client.post("/api/v1/chat", json={"message": "make a report"},
                              headers=auth(token))).json()
    assert "create_report" not in llm.bound_tools[0]
    assert "query_database" in llm.bound_tools[0]
    assert body["type"] == "final"
    assert "lacks 'write' permission" in body["content"]


async def test_invalid_arguments_are_caught_before_running(client, llm):
    _, token = await make_user()
    llm.intent = "tools"
    llm.script = [
        tool_call("calculate", {"expression": "1+1", "user_id": "someone-else"}),
        lambda msgs: AIMessage(content=last_tool_payload(msgs)["error"]),
    ]
    body = (await client.post("/api/v1/chat", json={"message": "1+1"},
                              headers=auth(token))).json()
    assert "Unknown argument 'user_id'" in body["content"]


async def test_tool_rounds_are_bounded(client, llm, monkeypatch):
    monkeypatch.setattr(get_settings(), "AGENT_MAX_TOOL_ROUNDS", 2)
    _, token = await make_user()
    llm.intent = "tools"
    llm.script = [tool_call("calculate", {"expression": "1+1"}) for _ in range(2)] + [
        AIMessage(content="Stopping here.")]
    body = (await client.post("/api/v1/chat", json={"message": "loop"},
                              headers=auth(token))).json()
    assert body["content"] == "Stopping here."
    assert llm.bound_tools[-1:] != [[]]  # tools were offered only while budget remained
    assert len(llm.bound_tools) == 2


async def test_follow_up_sees_conversation_history(client, llm):
    _, token = await make_user()
    llm.script = [AIMessage(content="Paris.")]
    first = (await client.post("/api/v1/chat", json={"message": "Capital of France?"},
                               headers=auth(token))).json()
    llm.script = [lambda msgs: AIMessage(content=str(len(msgs)))]
    second = (await client.post("/api/v1/chat",
                                json={"message": "And Spain?",
                                      "conversation_id": first["conversation_id"]},
                                headers=auth(token))).json()
    assert second["content"] == "4"  # system + previous Q + previous A + new question


async def test_stream_emits_steps(client, llm):
    _, token = await make_user()
    llm.script = [AIMessage(content="Streamed.")]
    async with client.stream("POST", "/api/v1/chat/stream", json={"message": "hi"},
                             headers=auth(token)) as r:
        text = "".join([chunk async for chunk in r.aiter_text()])
    assert "event: start" in text
    assert "event: step" in text
    assert "event: final" in text and "Streamed." in text


def test_llm_failures_are_explained_without_provider_internals():
    from backend.app.agents.nodes.agent import llm_failure_message

    quota = llm_failure_message(RuntimeError("429 RESOURCE_EXHAUSTED {'error': {'code': 429}}"))
    assert "quota" in quota and "{" not in quota
    assert "overloaded" in llm_failure_message(RuntimeError("503 UNAVAILABLE"))
    assert "network" in llm_failure_message(type("ReadError", (Exception,), {})())
    assert llm_failure_message(ValueError("odd")).startswith("Sorry")


async def test_run_finishes_and_saves_answer_after_client_disconnects(client, llm, monkeypatch):
    """A visitor who reloads or leaves mid-run still gets the answer in the conversation."""
    import asyncio
    import uuid

    from backend.app.agents import runner
    from backend.app.database.connection import async_session_factory
    from backend.app.database.models import Execution, Message

    user, _ = await make_user()
    gate = asyncio.Event()
    original = type(llm)._agenerate

    calls = []

    async def slow_agenerate(self, *args, **kwargs):
        calls.append(1)
        if len(calls) > 1:  # the supervisor answers; the agent waits for the disconnect
            await gate.wait()
        return await original(self, *args, **kwargs)

    monkeypatch.setattr(type(llm), "_agenerate", slow_agenerate)
    llm.script = [AIMessage(content="Saved even though you left.")]

    events = runner.start_run(user, "hello")
    start = await events.__anext__()
    step = await events.__anext__()  # supervisor done; the agent step is now waiting
    assert start["type"] == "start" and step["type"] == "step"
    await events.aclose()  # the browser disconnects mid-run

    gate.set()
    await runner.wait_for_background_runs()

    async with async_session_factory() as session:
        execution = await session.get(Execution, uuid.UUID(start["execution_id"]))
        assert execution.status == "completed"
        answers = (await session.execute(
            Message.__table__.select().where(
                Message.conversation_id == uuid.UUID(start["conversation_id"]),
                Message.role == "assistant"))).all()
    assert [a.content for a in answers] == ["Saved even though you left."]


async def test_runs_cut_off_by_a_restart_are_marked(platform):
    from backend.app.agents.runner import mark_interrupted_runs
    from backend.app.database.connection import async_session_factory
    from backend.app.database.models import Execution

    user, _ = await make_user()
    async with async_session_factory() as session:
        stuck = Execution(user_id=user.id, input_query="hi", status="executing")
        paused = Execution(user_id=user.id, input_query="report", status="waiting_approval")
        session.add_all([stuck, paused])
        await session.commit()

    assert await mark_interrupted_runs() >= 1
    async with async_session_factory() as session:
        assert (await session.get(Execution, stuck.id)).status == "failed"
        assert (await session.get(Execution, paused.id)).status == "waiting_approval"
