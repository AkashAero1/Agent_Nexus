"""Text embeddings: local sentence-transformers or the Gemini embedding API.

Both produce 384-dimensional, L2-normalised vectors, so they fit the same
pgvector column.  Switch with EMBEDDING_PROVIDER (re-index documents after
switching: vectors from different models are not comparable).
"""

from __future__ import annotations

import hashlib
import logging
import re
import time

import numpy as np

from backend.app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

DIMENSION = 384

LOCAL_MODELS_MISSING = (
    "Local models need the optional dependencies: pip install '.[local]'. "
    "Or use EMBEDDING_PROVIDER=gemini and RERANKER_ENABLED=false."
)


def import_sentence_transformers():
    try:
        import sentence_transformers
    except ImportError as exc:
        raise RuntimeError(LOCAL_MODELS_MISSING) from exc
    return sentence_transformers


class EmbeddingService:
    """Local embeddings with sentence-transformers (default: all-MiniLM-L6-v2)."""

    def __init__(self, model_name: str | None = None) -> None:
        self._model_name = model_name or settings.EMBEDDING_MODEL_NAME
        self._model = None

    def _load_model(self):
        if self._model is None:
            st = import_sentence_transformers()

            logger.info("Loading embedding model: %s", self._model_name)
            self._model = st.SentenceTransformer(self._model_name)
        return self._model

    def embed_texts(self, texts: list[str], batch_size: int = 32) -> list[list[float]]:
        if not texts:
            return []
        vectors = self._load_model().encode(
            texts, batch_size=batch_size, normalize_embeddings=True, show_progress_bar=False
        )
        return [v.tolist() for v in vectors]

    def embed_query(self, query: str) -> list[float]:
        return self.embed_texts([query])[0]


class GeminiEmbeddingService:
    """Gemini API embeddings (gemini-embedding-001), truncated to 384 dims and re-normalised."""

    MODEL = "gemini-embedding-001"
    BATCH = 50
    MAX_RETRIES = 4

    def __init__(self) -> None:
        from google import genai

        self._client = genai.Client(api_key=settings.GOOGLE_API_KEY)
        self._cache: dict[str, list[float]] = {}  # identical text → same vector, no API call

    def _call(self, batch: list[str], task_type: str):
        from google.genai import errors, types

        for attempt in range(self.MAX_RETRIES + 1):
            try:
                return self._client.models.embed_content(
                    model=self.MODEL,
                    contents=batch,
                    config=types.EmbedContentConfig(output_dimensionality=DIMENSION,
                                                    task_type=task_type),
                )
            except errors.ClientError as exc:
                if exc.code != 429 or attempt == self.MAX_RETRIES:
                    raise
                match = re.search(r"retry in ([\d.]+)s", str(exc))
                delay = min(float(match.group(1)) + 1 if match else 15.0 * (attempt + 1), 65.0)
                logger.warning("Gemini embedding rate limit; retrying in %.0f s", delay)
                time.sleep(delay)
        raise RuntimeError("unreachable")

    def _embed(self, texts: list[str], task_type: str) -> list[list[float]]:
        keys = [hashlib.sha256(f"{task_type}:{t}".encode()).hexdigest() for t in texts]
        missing = list(dict.fromkeys(i for i, k in enumerate(keys) if k not in self._cache))
        for start in range(0, len(missing), self.BATCH):
            idx = missing[start : start + self.BATCH]
            response = self._call([texts[i] for i in idx], task_type)
            for i, item in zip(idx, response.embeddings, strict=True):
                v = np.asarray(item.values, dtype=np.float32)
                norm = np.linalg.norm(v)
                self._cache[keys[i]] = (v / norm if norm else v).tolist()
        if len(self._cache) > 20_000:
            self._cache.clear()
        return [self._cache[k] for k in keys]

    def embed_texts(self, texts: list[str], batch_size: int = 32) -> list[list[float]]:
        return self._embed(texts, "RETRIEVAL_DOCUMENT") if texts else []

    def embed_query(self, query: str) -> list[float]:
        return self._embed([query], "RETRIEVAL_QUERY")[0]


def create_embedder() -> EmbeddingService | GeminiEmbeddingService:
    if settings.EMBEDDING_PROVIDER == "gemini":
        return GeminiEmbeddingService()
    return EmbeddingService()
