"""Reranker: cross-encoder reranking of retrieved passages."""

from __future__ import annotations

import logging
from typing import Any

from backend.app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class Reranker:
    """Rerank retrieved chunks using a cross-encoder model.

    Scores each (query, passage) pair for relevance and returns
    the top-k most relevant passages.
    """

    def __init__(self, model_name: str | None = None) -> None:
        self._model_name = model_name or settings.RERANKER_MODEL_NAME
        self._model = None

    def _load_model(self):
        """Lazy-load the cross-encoder model."""
        if self._model is None:
            from backend.app.rag.embeddings import import_sentence_transformers

            logger.info("Loading reranker model: %s", self._model_name)
            self._model = import_sentence_transformers().CrossEncoder(self._model_name)
            logger.info("Reranker model loaded")
        return self._model

    def rerank(
        self,
        query: str,
        results: list[dict[str, Any]],
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        """Rerank results by cross-encoder relevance score.

        Args:
            query: The user's query.
            results: List of result dicts (must have 'content' key).
            top_k: Number of top results to return.

        Returns:
            Reranked list of result dicts with added 'rerank_score'.
        """
        if not results:
            return []

        if len(results) <= 1:
            return results

        model = self._load_model()

        # Build query-passage pairs
        pairs = [(query, r["content"]) for r in results]

        # Score all pairs
        scores = model.predict(pairs)

        # Attach scores and sort
        for result, score in zip(results, scores, strict=True):
            result["rerank_score"] = float(score)

        reranked = sorted(results, key=lambda r: r["rerank_score"], reverse=True)

        logger.info(
            "Reranked %d results, top score: %.4f",
            len(reranked),
            reranked[0]["rerank_score"] if reranked else 0,
        )

        return reranked[:top_k]
