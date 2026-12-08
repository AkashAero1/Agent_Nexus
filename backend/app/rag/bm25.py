"""BM25 lexical search index using rank_bm25."""

from __future__ import annotations

import logging
import re
from typing import Any

from rank_bm25 import BM25Okapi

logger = logging.getLogger(__name__)


class BM25Index:
    """BM25-based lexical search over document chunks.

    Maintains an in-memory BM25 index that is rebuilt when documents
    are added or removed.
    """

    def __init__(self) -> None:
        self._documents: list[dict[str, Any]] = []  # chunk metadata
        self._tokenized: list[list[str]] = []
        self._index: BM25Okapi | None = None

    def index_documents(self, chunks: list[dict[str, Any]]) -> None:
        """Build or rebuild the BM25 index from a list of chunks.

        Args:
            chunks: List of dicts with at least 'content' and 'chunk_id'.
        """
        self._documents = chunks
        self._tokenized = [self._tokenize(c["content"]) for c in chunks]

        if self._tokenized:
            self._index = BM25Okapi(self._tokenized)
            logger.info("BM25 index built with %d documents", len(chunks))
        else:
            self._index = None

    def add_documents(self, chunks: list[dict[str, Any]]) -> None:
        """Add chunks to the existing index (rebuilds)."""
        self._documents.extend(chunks)
        self._tokenized.extend([self._tokenize(c["content"]) for c in chunks])

        if self._tokenized:
            self._index = BM25Okapi(self._tokenized)

    def search(self, query: str, top_k: int = 10) -> list[dict[str, Any]]:
        """Search the index for the most relevant chunks.

        Args:
            query: Search query string.
            top_k: Maximum results to return.

        Returns:
            List of result dicts with 'chunk_id', 'content', 'score', etc.
        """
        if not self._index or not self._documents:
            return []

        tokenized_query = self._tokenize(query)
        scores = self._index.get_scores(tokenized_query)

        # Get top-k indices sorted by score descending
        scored_indices = sorted(
            enumerate(scores),
            key=lambda x: x[1],
            reverse=True,
        )[:top_k]

        results = []
        for idx, score in scored_indices:
            if score <= 0:
                continue
            doc = self._documents[idx].copy()
            doc["score"] = float(score)
            doc["retrieval_method"] = "bm25"
            results.append(doc)

        return results

    def _tokenize(self, text: str) -> list[str]:
        """Simple whitespace + punctuation tokenisation with lowercasing."""
        text = text.lower()
        text = re.sub(r"[^\w\s]", " ", text)
        tokens = text.split()
        # Remove very short tokens
        return [t for t in tokens if len(t) > 1]

    @property
    def document_count(self) -> int:
        return len(self._documents)

    def clear(self) -> None:
        """Remove all documents from the index."""
        self._documents.clear()
        self._tokenized.clear()
        self._index = None
