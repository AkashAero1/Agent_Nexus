"""Re-embed every stored chunk with the embedding model currently configured.

Vectors from different models are not comparable, so after switching the embedding model
(RETRIEVAL_FINETUNED / FINETUNED_EMBEDDING_MODEL, EMBEDDING_MODEL_NAME or
EMBEDDING_PROVIDER), stored chunks must be re-embedded or vector search returns noise.
Chunk text is unchanged; only the embedding column is rewritten.

    python -m scripts.reindex
"""

from __future__ import annotations

import asyncio
import logging

from sqlalchemy import select

from backend.app.config import get_settings
from backend.app.database.connection import async_engine, async_session_factory
from backend.app.database.models import Document, DocumentChunk
from backend.app.rag.service import get_embedder

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
logger = logging.getLogger("reindex")


async def reindex() -> int:
    settings = get_settings()
    model = settings.EMBEDDING_PROVIDER if settings.EMBEDDING_PROVIDER == "gemini" \
        else settings.embedding_model
    logger.info("Embedding model: %s", model)
    embedder = get_embedder()
    total = 0
    async with async_session_factory() as session:
        doc_ids = (await session.execute(
            select(Document.id).where(Document.status == "ready")
        )).scalars().all()
        for doc_id in doc_ids:
            chunks = (await session.execute(
                select(DocumentChunk).where(DocumentChunk.document_id == doc_id)
                .order_by(DocumentChunk.chunk_index)
            )).scalars().all()
            if not chunks:
                continue
            vectors = await asyncio.to_thread(embedder.embed_texts, [c.content for c in chunks])
            for chunk, vector in zip(chunks, vectors, strict=True):
                chunk.embedding = vector
            total += len(chunks)
        await session.commit()
    logger.info("Re-embedded %d chunks in %d documents", total, len(doc_ids))
    return total


async def main() -> None:
    try:
        await reindex()
    finally:
        await async_engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
