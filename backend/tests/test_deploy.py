"""Public-demo deployment features: serving the UI, usage limits and the demo reset."""

from __future__ import annotations

import uuid

import httpx
import pytest
from fastapi import HTTPException
from sqlalchemy import select

from backend.app.database.connection import async_session_factory
from backend.app.database.models import (
    Conversation,
    Document,
    DocumentChunk,
    Execution,
    ExecutionEvent,
    Message,
    User,
)
from backend.app.security.auth import hash_password

# ── Serving the built UI ─────────────────────────────────────────────────────


async def test_api_serves_built_ui_with_client_side_routes(tmp_path, monkeypatch):
    from backend.app import main

    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<html>app shell</html>")
    (tmp_path / "assets" / "app-1a2b.js").write_text("console.log(1)")
    monkeypatch.setattr(main.settings, "FRONTEND_DIST", str(tmp_path))
    app = main.create_app()

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                 base_url="http://test") as c:
        assert "app shell" in (await c.get("/")).text
        assert "app shell" in (await c.get("/approvals")).text  # SPA route
        asset = await c.get("/assets/app-1a2b.js")
        assert asset.text == "console.log(1)" and "immutable" in asset.headers["cache-control"]
        assert (await c.get("/api/v1/nope")).status_code == 404  # API stays JSON 404
        assert (await c.get("/health")).json()["status"] == "healthy"
        assert "app shell" in (await c.get("/../../etc/passwd")).text  # no traversal


async def test_without_a_build_root_points_at_api_docs(tmp_path, monkeypatch):
    from backend.app import main

    monkeypatch.setattr(main.settings, "FRONTEND_DIST", str(tmp_path / "missing"))
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.create_app()),
                                 base_url="http://test") as c:
        r = await c.get("/")
        assert r.status_code == 307 and r.headers["location"] == "/docs"


# ── Usage limits ─────────────────────────────────────────────────────────────


def test_rate_limits_per_visitor_and_globally(monkeypatch):
    from backend.app.config import get_settings
    from backend.app.security.rate_limit import RateLimiter

    settings = get_settings()
    monkeypatch.setattr(settings, "CHAT_LIMIT_PER_MINUTE", 2)
    monkeypatch.setattr(settings, "CHAT_LIMIT_PER_DAY", 3)
    monkeypatch.setattr(settings, "CHAT_LIMIT_GLOBAL_PER_DAY", 4)
    limiter = RateLimiter()

    limiter.check("a", now=0)
    limiter.check("a", now=1)
    with pytest.raises(HTTPException) as minute:
        limiter.check("a", now=2)
    assert minute.value.status_code == 429 and int(minute.value.headers["Retry-After"]) >= 58

    limiter.check("a", now=61)  # minute window moved on; 3rd of the day
    with pytest.raises(HTTPException, match="today's message limit"):
        limiter.check("a", now=200)

    limiter.check("b", now=200)  # 4th overall
    with pytest.raises(HTTPException, match="daily usage limit"):
        limiter.check("c", now=201)


async def test_chat_endpoint_returns_429_when_limited(client, monkeypatch):
    from backend.app.config import get_settings
    from backend.app.security.rate_limit import limiter

    from .conftest import auth, make_user

    monkeypatch.setattr(get_settings(), "CHAT_LIMIT_PER_MINUTE", 1)
    limiter.reset()
    _, token = await make_user()
    try:
        limiter.check("127.0.0.1")  # spend this visitor's budget
        r = await client.post("/api/v1/chat", json={"message": "hi"}, headers=auth(token))
        assert r.status_code == 429 and "wait" in r.json()["detail"]
    finally:
        limiter.reset()


# ── Demo reset ───────────────────────────────────────────────────────────────


async def _user(session, username: str, role: str) -> User:
    user = (await session.execute(
        select(User).where(User.username == username))).scalar_one_or_none()
    if user is None:
        user = User(username=username, email=f"{username}@test.example", role=role,
                    hashed_password=hash_password("x" * 10))
        session.add(user)
        await session.flush()
    return user


async def _activity(session, user: User, filename: str, tmp_path) -> dict:
    conv = Conversation(user_id=user.id, title="t")
    session.add(conv)
    await session.flush()
    session.add(Message(conversation_id=conv.id, role="user", content="hello"))
    run = Execution(user_id=user.id, conversation_id=conv.id, input_query="hello")
    session.add(run)
    await session.flush()
    session.add(ExecutionEvent(execution_id=run.id, event_type="node_completed"))
    path = tmp_path / f"{uuid.uuid4().hex}.md"
    path.write_text("x")
    doc = Document(uploaded_by=user.id, filename=filename, file_path=str(path),
                   file_type="md", file_size_bytes=1, status="ready")
    session.add(doc)
    await session.flush()
    session.add(DocumentChunk(document_id=doc.id, chunk_index=0, content="x"))
    return {"conv": conv.id, "run": run.id, "doc": doc.id, "path": path}


async def test_demo_reset_clears_visitor_activity_only(platform, tmp_path, monkeypatch):
    from backend.app.config import get_settings
    from backend.app.demo_reset import reset_demo_activity

    generated = tmp_path / "generated"
    generated.mkdir()
    (generated / "report.md").write_text("visitor report")
    monkeypatch.setattr(get_settings(), "GENERATED_DIR", str(generated))

    async with async_session_factory() as session:
        olivia = await _user(session, "olivia", "operator")  # a demo account
        outsider = await _user(session, f"real_{uuid.uuid4().hex[:6]}", "user")
        upload = await _activity(session, olivia, "visitor_upload.pdf", tmp_path)
        sample = await _activity(session, olivia, "employee_handbook.md", tmp_path)
        keep = await _activity(session, outsider, "mine.pdf", tmp_path)
        await session.commit()

    deleted_threads = []

    class Saver:
        async def adelete_thread(self, thread_id):
            deleted_threads.append(thread_id)

    async with async_session_factory() as session:
        counts = await reset_demo_activity(session, Saver())
        await session.commit()
    assert counts["executions"] >= 2 and counts["documents"] >= 1

    async with async_session_factory() as session:
        assert await session.get(Conversation, upload["conv"]) is None
        assert await session.get(Execution, upload["run"]) is None
        assert await session.get(Document, upload["doc"]) is None  # visitor upload gone
        assert not upload["path"].exists()
        assert await session.get(Document, sample["doc"]) is not None  # seeded doc kept
        assert await session.get(Conversation, keep["conv"]) is not None  # others untouched
        assert await session.get(Document, keep["doc"]) is not None
    assert str(upload["run"]) in deleted_threads
    assert list(generated.iterdir()) == []
