"""The fine-tuned retrieval models are used only when RETRIEVAL_FINETUNED is on."""

from __future__ import annotations

from backend.app.config import Settings
from backend.app.rag import embeddings, reranker

BASE_EMBEDDER = "sentence-transformers/all-MiniLM-L6-v2"
BASE_RERANKER = "cross-encoder/ms-marco-MiniLM-L-6-v2"


def make(**overrides) -> Settings:
    return Settings(_env_file=None, **overrides)


def test_default_keeps_the_base_models():
    s = make()
    assert s.RETRIEVAL_FINETUNED is False
    assert s.embedding_model == BASE_EMBEDDER
    assert s.reranker_model == BASE_RERANKER


def test_paths_alone_do_not_switch_models():
    s = make(FINETUNED_EMBEDDING_MODEL="/models/bi", FINETUNED_RERANKER_MODEL="/models/ce")
    assert s.embedding_model == BASE_EMBEDDER
    assert s.reranker_model == BASE_RERANKER


def test_flag_on_uses_the_fine_tuned_models():
    s = make(RETRIEVAL_FINETUNED=True, FINETUNED_EMBEDDING_MODEL="/models/bi",
             FINETUNED_RERANKER_MODEL="/models/ce")
    assert s.embedding_model == "/models/bi"
    assert s.reranker_model == "/models/ce"


def test_flag_on_with_one_path_switches_only_that_model():
    s = make(RETRIEVAL_FINETUNED=True, FINETUNED_RERANKER_MODEL="/models/ce")
    assert s.embedding_model == BASE_EMBEDDER
    assert s.reranker_model == "/models/ce"


def test_services_read_the_flag(monkeypatch):
    s = make(RETRIEVAL_FINETUNED=True, FINETUNED_EMBEDDING_MODEL="/models/bi",
             FINETUNED_RERANKER_MODEL="/models/ce")
    monkeypatch.setattr(embeddings, "settings", s)
    monkeypatch.setattr(reranker, "settings", s)
    assert embeddings.EmbeddingService()._model_name == "/models/bi"
    assert reranker.Reranker()._model_name == "/models/ce"
