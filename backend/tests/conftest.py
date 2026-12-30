"""Shared fixtures: isolated SQLite database, scripted LLM, deterministic embeddings.

The suite runs fully offline — no Gemini calls, no model downloads.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import uuid
from pathlib import Path
from typing import Any

# ── Environment must be set before any backend module is imported ────────────
_TMP = Path(tempfile.mkdtemp(prefix="agent_nexus_tests_"))
os.environ.update(
    DATABASE_URL=f"sqlite+aiosqlite:///{(_TMP / 'test.db').as_posix()}",
    UPLOAD_DIR=str(_TMP / "uploads"),
    GENERATED_DIR=str(_TMP / "generated"),
    DEMO_DB_PATH=str(_TMP / "demo_company.db"),
    GOOGLE_API_KEY="test-key",
    JWT_SECRET="test-secret-that-is-long-enough-for-hs256-signing",
    RERANKER_ENABLED="false",
    MODEL_WARMUP="false",
    LLM_FALLBACK_MODEL="",
    DEMO_MODE="false",
    MCP_TRANSPORT="inprocess",
)

import httpx  # noqa: E402
import numpy as np  # noqa: E402
import pytest  # noqa: E402
from langchain_core.language_models import BaseChatModel  # noqa: E402
from langchain_core.messages import AIMessage, BaseMessage, SystemMessage  # noqa: E402
from langchain_core.outputs import ChatGeneration, ChatResult  # noqa: E402
from langgraph.checkpoint.memory import MemorySaver  # noqa: E402
from pydantic import Field  # noqa: E402

from backend.app.agents.graph import compile_graph  # noqa: E402
from backend.app.database.connection import async_session_factory, init_db  # noqa: E402
from backend.app.database.models import User  # noqa: E402
from backend.app.mcp.client_manager import get_mcp_manager  # noqa: E402
from backend.app.security.auth import create_access_token, hash_password  # noqa: E402

SAMPLE_DOCS = Path(__file__).resolve().parents[2] / "sample_docs"


# ── Fakes ────────────────────────────────────────────────────────────────────


class FakeEmbedder:
    """Hashed bag-of-words vectors: texts sharing words get similar embeddings."""

    dim = 384

    def _vec(self, text: str) -> list[float]:
        v = np.zeros(self.dim, dtype=np.float32)
        for token in re.findall(r"[a-z0-9]+", text.lower()):
            if len(token) > 2:
                v[int(hashlib.md5(token.encode()).hexdigest(), 16) % self.dim] += 1.0
        norm = np.linalg.norm(v)
        return (v / norm if norm else v).tolist()

    def embed_texts(self, texts: list[str], batch_size: int = 32) -> list[list[float]]:
        return [self._vec(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vec(text)


class ScriptedLLM(BaseChatModel):
    """Answers the supervisor with ``intent``; replays ``script`` for agent turns."""

    intent: str = "direct_answer"
    script: list[Any] = Field(default_factory=list)
    seen: list[list[BaseMessage]] = Field(default_factory=list)
    bound_tools: list[list[str]] = Field(default_factory=list)

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def bind_tools(self, tools, **kwargs):
        self.bound_tools.append([t["function"]["name"] for t in tools])
        return self

    def _reply(self, messages: list[BaseMessage]) -> AIMessage:
        first = messages[0]
        if isinstance(first, SystemMessage) and "supervisor of Agent Nexus" in first.content:
            return AIMessage(content=json.dumps(
                {"intent": self.intent, "reasoning": "test", "plan": ["Do the thing"]}))
        self.seen.append(messages)
        step = self.script.pop(0) if self.script else AIMessage(content="Done.")
        return step(messages) if callable(step) else step

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        return ChatResult(generations=[ChatGeneration(message=self._reply(messages))])


def tool_call(name: str, args: dict[str, Any], call_id: str | None = None) -> AIMessage:
    return AIMessage(content="", tool_calls=[
        {"name": name, "args": args, "id": call_id or f"call_{uuid.uuid4().hex[:8]}"}])


# ── Fixtures ─────────────────────────────────────────────────────────────────


@pytest.fixture(autouse=True)
def fake_embedder(monkeypatch):
    embedder = FakeEmbedder()
    monkeypatch.setattr("backend.app.rag.service.get_embedder", lambda: embedder)
    return embedder


@pytest.fixture
def llm(monkeypatch) -> ScriptedLLM:
    model = ScriptedLLM()
    for module in ("supervisor", "agent"):
        monkeypatch.setattr(f"backend.app.agents.nodes.{module}.get_llm",
                            lambda temperature=0.2, **kwargs: model)
    return model


@pytest.fixture
async def platform():
    """Database tables, MCP tool discovery and a compiled agent graph."""
    await init_db()
    manager = get_mcp_manager()
    if not manager.tools:
        await manager.refresh()
    compile_graph(MemorySaver())
    return manager


async def make_user(role: str = "user") -> tuple[User, str]:
    name = f"{role}_{uuid.uuid4().hex[:8]}"
    async with async_session_factory() as session:
        user = User(username=name, email=f"{name}@test.example", role=role,
                    hashed_password=hash_password("password123"))
        session.add(user)
        await session.commit()
    return user, create_access_token(user.id, user.username, user.role)


@pytest.fixture
async def client(platform):
    from backend.app.main import app

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                 base_url="http://test", timeout=60) as c:
        yield c


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}
