"""Reopening a chat always shows what happened, and model calls fail over quickly."""

from __future__ import annotations

import uuid

from sqlalchemy import select

from backend.app.agents import runner
from backend.app.database.connection import async_session_factory
from backend.app.database.models import Conversation, Execution, Message

from .conftest import auth, make_user


async def _assistant_messages(conversation_id: uuid.UUID) -> list[Message]:
    async with async_session_factory() as session:
        return list((await session.execute(
            select(Message).where(Message.conversation_id == conversation_id,
                                  Message.role == "assistant"))).scalars())


async def test_reopened_chat_reports_an_answer_still_being_written(client):
    user, token = await make_user()
    async with async_session_factory() as session:
        conversation = Conversation(user_id=user.id, title="slow question")
        session.add(conversation)
        await session.flush()
        session.add(Message(conversation_id=conversation.id, role="user", content="slow question"))
        execution = Execution(user_id=user.id, conversation_id=conversation.id,
                              input_query="slow question", status="executing")
        session.add(execution)
        await session.commit()

    r = await client.get(f"/api/v1/conversations/{conversation.id}", headers=auth(token))
    assert r.status_code == 200, r.text
    assert r.json()["running"] is True

    async with async_session_factory() as session:
        (await session.get(Execution, execution.id)).status = "completed"
        await session.commit()
    r = await client.get(f"/api/v1/conversations/{conversation.id}", headers=auth(token))
    assert r.json()["running"] is False


async def test_run_cut_off_by_restart_leaves_a_message_in_the_chat(platform):
    user, _ = await make_user()
    async with async_session_factory() as session:
        conversation = Conversation(user_id=user.id, title="hi")
        session.add(conversation)
        await session.flush()
        session.add(Execution(user_id=user.id, conversation_id=conversation.id,
                              input_query="hi", status="started"))
        await session.commit()

    assert await runner.mark_interrupted_runs() >= 1
    [msg] = await _assistant_messages(conversation.id)
    assert msg.content == runner.INTERRUPTED_TEXT
    assert msg.metadata_["status"] == "failed"


async def test_failed_run_leaves_a_message_without_the_raw_error(platform, monkeypatch):
    class BrokenGraph:
        async def astream(self, *args, **kwargs):
            raise RuntimeError("internal detail: db password=hunter2")
            yield  # pragma: no cover  (makes this an async generator)

    monkeypatch.setattr(runner, "get_graph", lambda: BrokenGraph())
    user, _ = await make_user()
    last = await runner.collect(runner.start_run(user, "hello"))
    assert last["type"] == "error"

    async with async_session_factory() as session:
        conversation_id = (await session.execute(
            select(Execution.conversation_id).where(Execution.id == uuid.UUID(
                last["execution_id"])))).scalar_one()
    [msg] = await _assistant_messages(conversation_id)
    assert msg.content == runner.FAILED_TEXT
    assert "hunter2" not in msg.content
    assert msg.metadata_["status"] == "failed"


async def test_supervisor_uses_the_light_model_and_falls_back_to_the_main_one(platform,
                                                                              monkeypatch):
    from langchain_core.messages import AIMessage, HumanMessage

    from backend.app.agents.nodes import supervisor
    from backend.app.config import get_settings

    calls: dict = {}

    class Classifier:
        async def ainvoke(self, messages):
            return AIMessage(content='{"intent": "knowledge", "reasoning": "x", "plan": []}')

    def fake_get_llm(temperature=0.2, model=None):
        calls["model"] = model
        return Classifier()

    def fake_with_fallback(primary, build, temperature, fallback_model=None):
        calls["fallback"] = fallback_model
        return build(primary)

    monkeypatch.setattr(supervisor, "get_llm", fake_get_llm)
    monkeypatch.setattr(supervisor, "with_fallback", fake_with_fallback)
    out = await supervisor.supervisor_node({"user_query": "leave policy?",
                                            "messages": [HumanMessage(content="leave policy?")]})
    settings = get_settings()
    assert out["intent"] == "knowledge"
    assert calls == {"model": settings.SUPERVISOR_MODEL, "fallback": settings.LLM_MODEL}


def test_model_calls_fail_over_quickly():
    from backend.app.agents.llm import _gemini
    from backend.app.config import get_settings

    assert get_settings().LLM_TIMEOUT_SECONDS == 20
    _gemini.cache_clear()
    model = _gemini(0.2)
    assert model.max_retries == 0
    assert model.timeout == 20
    _gemini.cache_clear()
