"""LLM access and prompt loading.

All model access goes through ``get_llm`` so tests can swap in a fake model.
"""

from __future__ import annotations

from collections.abc import Callable
from functools import cache
from pathlib import Path
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.runnables import Runnable

from backend.app.config import get_settings

PROMPTS_DIR = Path(__file__).parent / "prompts"


class LLMNotConfiguredError(RuntimeError):
    pass


@cache
def _gemini(temperature: float, model: str | None = None) -> BaseChatModel:
    from langchain_google_genai import ChatGoogleGenerativeAI

    settings = get_settings()
    if not settings.GOOGLE_API_KEY or settings.GOOGLE_API_KEY.startswith("your-"):
        raise LLMNotConfiguredError("GOOGLE_API_KEY is not set in .env")
    return ChatGoogleGenerativeAI(
        model=model or settings.LLM_MODEL,
        google_api_key=settings.GOOGLE_API_KEY,
        temperature=temperature,
        timeout=settings.LLM_TIMEOUT_SECONDS,
        max_retries=0,  # no same-model retry: a slow or busy model fails over to the fallback
        # Thinking models reason before answering; for short RAG/tool answers that mostly
        # adds latency (a 1-line classification took 94 s on the free tier vs 15 s minimal).
        thinking_config=(
            {"thinking_level": settings.LLM_THINKING_LEVEL} if settings.LLM_THINKING_LEVEL else None
        ),
    )


def get_llm(temperature: float = 0.2, model: str | None = None) -> BaseChatModel:
    return _gemini(temperature, model or None)


def get_fallback_llm(temperature: float = 0.2) -> BaseChatModel | None:
    """A second model to try when the primary is overloaded or unreachable."""
    model = get_settings().LLM_FALLBACK_MODEL
    return _gemini(temperature, model) if model else None


def with_fallback(primary: BaseChatModel, build: Callable[[BaseChatModel], Runnable],
                  temperature: float, fallback_model: str | None = None) -> Runnable:
    """``build(primary)``, retried as ``build(fallback model)`` if the primary errors
    or times out. ``fallback_model`` overrides LLM_FALLBACK_MODEL."""
    fallback = (_gemini(temperature, fallback_model) if fallback_model
                else get_fallback_llm(temperature))
    runnable = build(primary)
    return runnable.with_fallbacks([build(fallback)]) if fallback else runnable


@cache
def load_prompt(name: str) -> str:
    return (PROMPTS_DIR / f"{name}.txt").read_text(encoding="utf-8")


def message_text(content: Any) -> str:
    """Flatten a message's content (string or list of content parts) to text."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for part in content:
            if isinstance(part, str):
                parts.append(part)
            elif isinstance(part, dict) and part.get("type") == "text":
                parts.append(part.get("text", ""))
        return "".join(parts)
    return str(content or "")
