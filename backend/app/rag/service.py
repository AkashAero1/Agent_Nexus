"""RAG service: document ingestion and hybrid retrieval.

Ingestion:  load → parse → clean → chunk → embed → store (pgvector).
Retrieval:  vector search + BM25 over the user's own chunks
            → Reciprocal Rank Fusion → cross-encoder re-ranking.
"""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from functools import lru_cache
from typing import Any

import numpy as np
from sqlalchemy import delete, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.config import get_settings
from backend.app.database.models import Document, DocumentAccess, DocumentChunk
from backend.app.rag.bm25 import BM25Index
from backend.app.rag.embeddings import EmbeddingService, create_embedder
from backend.app.rag.fusion import RankFusion
from backend.app.rag.ingestion.chunker import DocumentChunker
from backend.app.rag.ingestion.cleaner import TextCleaner
from backend.app.rag.ingestion.loader import DocumentLoader
from backend.app.rag.ingestion.parser import DocumentParser
from backend.app.rag.reranker import Reranker

logger = logging.getLogger(__name__)
settings = get_settings()

# Upper bound on chunks scanned in Python (BM25 / SQLite vector fallback).
MAX_SCAN_CHUNKS = 5000


@lru_cache
def get_embedder():
    return create_embedder()


@lru_cache
def get_reranker() -> Reranker:
    return Reranker()


def warm_up() -> None:
    """Load local models now so the first chat doesn't pay for it. Blocking; run in a thread."""
    embedder = get_embedder()
    if isinstance(embedder, EmbeddingService):
        embedder._load_model()
    if settings.RERANKER_ENABLED:
        get_reranker()._load_model()


# ── Ingestion ────────────────────────────────────────────────────────────────


async def ingest_document(session: AsyncSession, document: Document) -> int:
    """Process an uploaded document into embedded chunks. Returns chunk count."""
    started = time.perf_counter()
    document.status = "processing"
    await session.flush()

    try:
        loaded = DocumentLoader().load(document.file_path)
        sections = DocumentParser().parse(loaded.text, loaded.page_texts)
        cleaner = TextCleaner()
        chunker = DocumentChunker(chunk_size=1000, chunk_overlap=150, min_chunk_size=40)

        chunks = []
        for section in sections:
            for chunk in chunker.chunk_text(
                cleaner.clean(section.content),
                page_number=section.page_number,
                section_header=section.section_header,
            ):
                chunk.chunk_index = len(chunks)
                chunks.append(chunk)

        if not chunks:
            raise ValueError("No extractable text found in document")

        texts = [c.content for c in chunks]
        embeddings = await asyncio.to_thread(get_embedder().embed_texts, texts)

        await session.execute(delete(DocumentChunk).where(DocumentChunk.document_id == document.id))
        for chunk, embedding in zip(chunks, embeddings, strict=True):
            session.add(
                DocumentChunk(
                    document_id=document.id,
                    chunk_index=chunk.chunk_index,
                    content=chunk.content,
                    embedding=embedding,
                    page_number=chunk.page_number,
                    section_header=chunk.section_header,
                    token_count=chunk.token_count,
                )
            )

        document.title = loaded.metadata.get("title") or document.filename
        document.author = loaded.metadata.get("author") or None
        document.page_count = loaded.page_count
        document.chunk_count = len(chunks)
        document.status = "ready"
        await session.flush()
        logger.info(
            "Ingested %s: %d chunks in %.0f ms",
            document.filename,
            len(chunks),
            (time.perf_counter() - started) * 1000,
        )
        return len(chunks)

    except Exception as exc:
        logger.exception("Ingestion failed for %s", document.filename)
        document.status = "error"
        document.metadata_ = {"error": str(exc)}
        await session.flush()
        raise


# ── Retrieval ────────────────────────────────────────────────────────────────


def _chunk_row_to_dict(chunk: DocumentChunk, filename: str) -> dict[str, Any]:
    return {
        "chunk_id": str(chunk.id),
        "document_id": str(chunk.document_id),
        "content": chunk.content,
        "page_number": chunk.page_number,
        "section_header": chunk.section_header,
        "chunk_index": chunk.chunk_index,
        "filename": filename,
    }


def visible_to(user_id: uuid.UUID, role: str | None):
    """SQL condition: documents this user may read (own uploads + shared with their role).

    With no role, only the user's own uploads are visible (fail closed).
    """
    own = Document.uploaded_by == user_id
    if not role:
        return own
    shared = Document.id.in_(
        select(DocumentAccess.document_id).where(DocumentAccess.role == role))
    return or_(own, shared)


async def _load_user_chunks(
    session: AsyncSession, user_id: uuid.UUID, role: str | None = None
) -> list[tuple[DocumentChunk, str]]:
    result = await session.execute(
        select(DocumentChunk, Document.filename)
        .join(Document, DocumentChunk.document_id == Document.id)
        .where(visible_to(user_id, role), Document.status == "ready")
        .limit(MAX_SCAN_CHUNKS)
    )
    return [(row[0], row[1]) for row in result.all()]


async def _vector_search_pg(
    session: AsyncSession, user_id: uuid.UUID, query_embedding: list[float], top_k: int,
    role: str | None = None,
) -> list[dict[str, Any]]:
    """Cosine-distance search in PostgreSQL using pgvector's ``<=>`` operator."""
    embedding_literal = "[" + ",".join(f"{x:.6f}" for x in query_embedding) + "]"
    result = await session.execute(
        text(
            """
            SELECT dc.id AS chunk_id, dc.document_id, dc.content, dc.page_number,
                   dc.section_header, dc.chunk_index, d.filename,
                   dc.embedding <=> CAST(:embedding AS vector) AS distance
            FROM document_chunks dc
            JOIN documents d ON d.id = dc.document_id
            WHERE d.status = 'ready'
              AND (d.uploaded_by = :user_id
                   OR d.id IN (SELECT da.document_id FROM document_access da
                               WHERE da.role = :role))
            ORDER BY distance
            LIMIT :top_k
            """
        ),
        # role None matches no access rows, so only the user's own documents remain
        {"embedding": embedding_literal, "user_id": user_id, "role": role, "top_k": top_k},
    )
    return [
        {
            "chunk_id": str(r.chunk_id),
            "document_id": str(r.document_id),
            "content": r.content,
            "page_number": r.page_number,
            "section_header": r.section_header,
            "chunk_index": r.chunk_index,
            "filename": r.filename,
            "score": 1.0 - float(r.distance),
            "retrieval_method": "vector",
        }
        for r in result.all()
    ]


def _vector_search_in_memory(
    rows: list[tuple[DocumentChunk, str]], query_embedding: list[float], top_k: int
) -> list[dict[str, Any]]:
    """Cosine similarity in NumPy — used when running on SQLite."""
    rows = [r for r in rows if r[0].embedding is not None]
    if not rows:
        return []
    matrix = np.array([np.asarray(r[0].embedding, dtype=np.float32) for r in rows])
    query = np.asarray(query_embedding, dtype=np.float32)
    norms = np.linalg.norm(matrix, axis=1) * (np.linalg.norm(query) or 1.0)
    scores = matrix @ query / np.where(norms == 0, 1.0, norms)
    best = np.argsort(-scores)[:top_k]
    results = []
    for i in best:
        item = _chunk_row_to_dict(*rows[int(i)])
        item["score"] = float(scores[int(i)])
        item["retrieval_method"] = "vector"
        results.append(item)
    return results


async def search(
    session: AsyncSession,
    query: str,
    user_id: uuid.UUID,
    top_k: int = 5,
    candidates: int = 20,
    role: str | None = None,
) -> list[dict[str, Any]]:
    """Hybrid search over the documents this user may read, best results first.

    That is their own uploads plus shared documents whose access list includes ``role``.
    """
    if not query.strip():
        return []

    rows = await _load_user_chunks(session, user_id, role)
    if not rows:
        return []

    query_embedding = await asyncio.to_thread(get_embedder().embed_query, query)
    if settings.is_sqlite:
        vector_hits = _vector_search_in_memory(rows, query_embedding, candidates)
    else:
        vector_hits = await _vector_search_pg(session, user_id, query_embedding, candidates,
                                             role)

    bm25 = BM25Index()
    bm25.index_documents([_chunk_row_to_dict(chunk, name) for chunk, name in rows])
    keyword_hits = bm25.search(query, top_k=candidates)

    fused = RankFusion(k=60).fuse(vector_hits, keyword_hits)[:candidates]

    if settings.RERANKER_ENABLED and len(fused) > 1:
        try:
            return await asyncio.to_thread(get_reranker().rerank, query, fused, top_k)
        except Exception:  # model download failure etc. — fall back to RRF order
            logger.exception("Re-ranking failed; using fused ranking")
    return fused[:top_k]
