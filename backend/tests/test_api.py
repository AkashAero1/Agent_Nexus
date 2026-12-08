"""Authentication, authorization boundaries and the knowledge-base API."""

from __future__ import annotations

import uuid

from .conftest import SAMPLE_DOCS, auth, make_user


async def test_health(client):
    assert (await client.get("/health")).json()["status"] == "healthy"
    assert (await client.get("/health/db")).json()["database"] == "connected"


async def test_requests_without_token_are_rejected(client):
    for path in ("/api/v1/auth/me", "/api/v1/conversations", "/api/v1/documents",
                 "/api/v1/approvals", "/api/v1/mcp/servers"):
        assert (await client.get(path)).status_code == 401, path
    bad = await client.get("/api/v1/auth/me", headers=auth("not-a-jwt"))
    assert bad.status_code == 401


async def test_register_login_refresh(client):
    name = f"u{uuid.uuid4().hex[:8]}"
    r = await client.post("/api/v1/auth/register", json={
        "email": f"{name}@test.example", "username": name, "password": "s3cure-pass",
        "role": "admin"})  # trying to self-promote
    assert r.status_code == 201, r.text
    assert r.json()["role"] == "user"

    tokens = (await client.post("/api/v1/auth/login", json={
        "username_or_email": name, "password": "s3cure-pass"})).json()
    me = (await client.get("/api/v1/auth/me", headers=auth(tokens["access_token"]))).json()
    assert me["username"] == name

    refreshed = await client.post("/api/v1/auth/refresh",
                                  json={"refresh_token": tokens["refresh_token"]})
    assert refreshed.status_code == 200
    assert (await client.post("/api/v1/auth/refresh",
                              json={"refresh_token": tokens["access_token"]})).status_code == 401

    wrong = await client.post("/api/v1/auth/login",
                              json={"username_or_email": name, "password": "nope-nope"})
    assert wrong.status_code == 401


async def test_upload_indexes_and_searches(client):
    _, token = await make_user()
    content = (SAMPLE_DOCS / "expense_policy.md").read_bytes()
    r = await client.post("/api/v1/documents/upload", headers=auth(token),
                          files={"file": ("expense_policy.md", content, "text/markdown")})
    assert r.status_code == 201, r.text

    docs = (await client.get("/api/v1/documents", headers=auth(token))).json()["items"]
    assert docs[0]["status"] == "ready" and docs[0]["chunk_count"] > 0

    hits = (await client.get("/api/v1/documents/search", params={"q": "hotel nightly limit"},
                             headers=auth(token))).json()["results"]
    assert "260 USD" in " ".join(h["content"] for h in hits)


async def test_upload_rejects_bad_files(client):
    _, token = await make_user()
    exe = await client.post("/api/v1/documents/upload", headers=auth(token),
                            files={"file": ("evil.exe", b"MZ...", "application/octet-stream")})
    assert exe.status_code == 400
    empty = await client.post("/api/v1/documents/upload", headers=auth(token),
                              files={"file": ("empty.txt", b"", "text/plain")})
    assert empty.status_code == 400


async def test_documents_are_private(client):
    _, owner = await make_user()
    _, other = await make_user()
    r = await client.post("/api/v1/documents/upload", headers=auth(owner),
                          files={"file": ("notes.txt", b"Quarterly planning notes " * 10,
                                          "text/plain")})
    doc_id = r.json()["id"]
    assert (await client.get(f"/api/v1/documents/{doc_id}", headers=auth(other))).status_code \
        == 404
    assert (await client.delete(f"/api/v1/documents/{doc_id}",
                                headers=auth(other))).status_code == 404


async def test_mcp_catalog_is_listed_and_refresh_is_admin_only(client):
    _, user_token = await make_user("user")
    _, admin_token = await make_user("admin")
    assert (await client.post("/api/v1/mcp/refresh",
                              headers=auth(user_token))).status_code == 403
    servers = (await client.post("/api/v1/mcp/refresh", headers=auth(admin_token))).json()
    assert {s["name"] for s in servers["items"]} == {
        "knowledge-server", "utility-server", "document-server", "data-server"}
    tools = (await client.get("/api/v1/mcp/tools", headers=auth(user_token))).json()["items"]
    report = next(t for t in tools if t["name"] == "create_report")
    assert report["requires_approval"] and report["permission_level"] == "write"


async def _ensure_demo_user(username: str) -> None:
    from sqlalchemy import select

    from backend.app.database.connection import async_session_factory
    from backend.app.database.models import User
    from backend.app.security.auth import hash_password
    from backend.app.security.demo import DEMO_BY_USERNAME

    account = DEMO_BY_USERNAME[username]
    async with async_session_factory() as session:
        exists = (await session.execute(
            select(User).where(User.username == username))).scalar_one_or_none()
        if exists is None:
            session.add(User(username=username, email=account.email, role=account.role,
                             hashed_password=hash_password("not-used-by-demo-login")))
            await session.commit()


async def test_demo_sign_in_is_off_by_default(client):
    assert (await client.get("/api/v1/auth/demo")).json()["enabled"] is False
    assert (await client.post("/api/v1/auth/demo/alice")).status_code == 404


async def test_demo_sign_in_only_for_demo_accounts(client, monkeypatch):
    from backend.app.api.routes import auth as auth_routes

    monkeypatch.setattr(auth_routes.settings, "DEMO_MODE", True)
    await _ensure_demo_user("victor")
    info = (await client.get("/api/v1/auth/demo")).json()
    assert info["enabled"] and {a["username"] for a in info["accounts"]} >= {"alice", "victor"}

    tokens = (await client.post("/api/v1/auth/demo/victor")).json()
    me = (await client.get("/api/v1/auth/me", headers=auth(tokens["access_token"]))).json()
    assert me["username"] == "victor" and me["role"] == "viewer"

    # A real (non-demo) account can never be entered without its password.
    user, _ = await make_user("admin")
    assert (await client.post(f"/api/v1/auth/demo/{user.username}")).status_code == 404


async def test_registration_can_be_disabled(client, monkeypatch):
    from backend.app.api.routes import auth as auth_routes

    monkeypatch.setattr(auth_routes.settings, "ALLOW_REGISTRATION", False)
    r = await client.post("/api/v1/auth/register", json={
        "username": "nobody1", "email": "nobody1@test.example", "password": "password123"})
    assert r.status_code == 403
    assert (await client.get("/api/v1/auth/demo")).json()["registration"] is False
