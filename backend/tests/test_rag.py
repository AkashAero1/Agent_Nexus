"""Ingestion and hybrid retrieval, including per-user isolation."""

from __future__ import annotations

import shutil
import uuid
from pathlib import Path

from backend.app.config import get_settings
from backend.app.database.connection import async_session_factory
from backend.app.database.models import Document
from backend.app.rag import service as rag
from backend.app.rag.citations import CitationManager
from backend.app.rag.fusion import RankFusion

from .conftest import SAMPLE_DOCS, make_user


async def ingest_sample(user, name: str) -> Document:
    doc_id = uuid.uuid4()
    target = Path(get_settings().UPLOAD_DIR) / str(user.id) / f"{doc_id}.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(SAMPLE_DOCS / name, target)
    async with async_session_factory() as session:
        doc = Document(id=doc_id, uploaded_by=user.id, filename=name, file_path=str(target),
                       file_type="md", file_size_bytes=target.stat().st_size)
        session.add(doc)
        await session.flush()
        await rag.ingest_document(session, doc)
        await session.commit()
        return doc


async def test_ingestion_creates_chunks_with_sections(platform):
    user, _ = await make_user()
    doc = await ingest_sample(user, "employee_handbook.md")
    assert doc.status == "ready"
    assert doc.chunk_count >= 5


async def test_hybrid_search_finds_the_right_passage(platform):
    user, _ = await make_user()
    await ingest_sample(user, "employee_handbook.md")
    await ingest_sample(user, "expense_policy.md")
    async with async_session_factory() as session:
        hits = await rag.search(session, "how many leave days can be carried forward", user.id)
    assert hits, "expected results"
    assert hits[0]["filename"] == "employee_handbook.md"
    assert "8 unused leave days" in hits[0]["content"]
    assert "rrf_score" in hits[0]


async def test_users_cannot_see_each_others_documents(platform):
    owner, _ = await make_user()
    stranger, _ = await make_user()
    await ingest_sample(owner, "it_security_policy.md")
    async with async_session_factory() as session:
        assert await rag.search(session, "password length MFA", owner.id)
        assert await rag.search(session, "password length MFA", stranger.id) == []


def test_rrf_rewards_agreement():
    a = [{"chunk_id": "x"}, {"chunk_id": "y"}]
    b = [{"chunk_id": "y"}, {"chunk_id": "z"}]
    fused = RankFusion(k=60).fuse(a, b)
    assert fused[0]["chunk_id"] == "y"


def test_citation_validation_flags_invented_sources():
    sources = [{"ref": "[Source 1]"}, {"ref": "[Source 2]"}]
    check = CitationManager().validate_citations("Per [Source 1] and [Source 7].", sources)
    assert check["valid_citations"] == ["[Source 1]"]
    assert check["invalid_citations"] == ["[Source 7]"]


def test_missing_local_models_give_a_clear_error(monkeypatch):
    import sys

    import pytest

    from backend.app.rag.embeddings import EmbeddingService
    from backend.app.rag.reranker import Reranker

    monkeypatch.setitem(sys.modules, "sentence_transformers", None)  # simulate lite install
    with pytest.raises(RuntimeError, match="EMBEDDING_PROVIDER=gemini"):
        EmbeddingService()._load_model()
    with pytest.raises(RuntimeError, match=r"\.\[local\]"):
        Reranker()._load_model()
