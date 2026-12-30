"""Application configuration loaded from environment variables (and ``.env``)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Central application settings."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Application ──────────────────────────────────────────────────────
    APP_NAME: str = "Agent Nexus"
    APP_VERSION: str = "0.2.0"
    DEBUG: bool = False

    # ── Database ─────────────────────────────────────────────────────────
    # PostgreSQL + pgvector in Docker; SQLite works for local dev and tests.
    DATABASE_URL: str = "postgresql+asyncpg://nexus:nexus_secret@localhost:5432/agent_nexus"

    # ── Authentication / JWT ─────────────────────────────────────────────
    JWT_SECRET: str = "CHANGE-ME-in-production-use-a-random-256-bit-key"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    # One-click sign-in as the seeded demo accounts (for a public showcase).
    DEMO_MODE: bool = False
    # Self-service sign-up. Turn off for a public demo (visitors use the demo accounts).
    ALLOW_REGISTRATION: bool = True

    # Agent-run limits for a public demo (0 = unlimited). See security/rate_limit.py.
    CHAT_LIMIT_PER_MINUTE: int = 0
    CHAT_LIMIT_PER_DAY: int = 0
    CHAT_LIMIT_GLOBAL_PER_DAY: int = 0
    # In demo mode, wipe visitors' chats, uploads and reports every N hours (0 = never).
    DEMO_RESET_HOURS: float = 0
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # ── Files ────────────────────────────────────────────────────────────
    UPLOAD_DIR: str = str(PROJECT_ROOT / "uploads")
    GENERATED_DIR: str = str(PROJECT_ROOT / "generated")
    # Built UI (pnpm build). If present, the API serves it too: one container, one URL.
    FRONTEND_DIST: str = str(PROJECT_ROOT / "frontend" / "dist")
    DEMO_DB_PATH: str = str(PROJECT_ROOT / "data" / "demo_company.db")
    MAX_UPLOAD_SIZE_MB: int = 50

    # ── LLM (Google Gemini) ──────────────────────────────────────────────
    GOOGLE_API_KEY: str = ""
    LLM_MODEL: str = "gemini-3.5-flash"
    LLM_FALLBACK_MODEL: str = "gemini-3.5-flash-lite"  # tried when the primary fails; "" = off
    # Seconds to wait for one model call before switching to LLM_FALLBACK_MODEL. Answers here
    # are short, so a call that takes longer is usually a busy model, not a long answer.
    LLM_TIMEOUT_SECONDS: int = 20
    # The supervisor only classifies the request, so a lighter, faster model is enough.
    # "" = use LLM_MODEL. If this model fails, the supervisor falls back to LLM_MODEL.
    SUPERVISOR_MODEL: str = "gemini-3.5-flash-lite"
    # Gemini 3 thinking level: minimal | low | medium | high, or "" for the model default.
    LLM_THINKING_LEVEL: str = "minimal"

    # ── Agent limits ─────────────────────────────────────────────────────
    AGENT_MAX_TOOL_ROUNDS: int = 6
    AGENT_HISTORY_MESSAGES: int = 10

    # ── MCP ──────────────────────────────────────────────────────────────
    # "inprocess": servers run inside the API process (in-memory MCP transport).
    # "http": servers run as separate services speaking MCP streamable-http.
    MCP_TRANSPORT: str = "inprocess"
    MCP_KNOWLEDGE_SERVER_URL: str = "http://localhost:8100/mcp"
    MCP_UTILITY_SERVER_URL: str = "http://localhost:8101/mcp"
    MCP_DOCUMENT_SERVER_URL: str = "http://localhost:8102/mcp"
    MCP_DATA_SERVER_URL: str = "http://localhost:8103/mcp"

    # ── Retrieval models ─────────────────────────────────────────────────
    # "local": sentence-transformers on CPU.  "gemini": gemini-embedding-001 via the API.
    EMBEDDING_PROVIDER: str = "local"
    EMBEDDING_MODEL_NAME: str = "sentence-transformers/all-MiniLM-L6-v2"
    RERANKER_MODEL_NAME: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    RERANKER_ENABLED: bool = True
    MODEL_WARMUP: bool = True  # load local embedding/reranker models at startup

    # Fine-tuned retrieval models (trained in the retrieval-finetune project). Off by default:
    # with RETRIEVAL_FINETUNED=false the two models above are used, exactly as before.
    # Each path is a saved sentence-transformers model folder; leave one empty to keep that
    # base model. After changing the embedding model, re-embed stored chunks:
    #     python -m scripts.reindex
    RETRIEVAL_FINETUNED: bool = False
    FINETUNED_EMBEDDING_MODEL: str = ""
    FINETUNED_RERANKER_MODEL: str = ""

    # ── Observability ───────────────────────────────────────────────────
    LANGSMITH_API_KEY: str = ""
    LANGSMITH_PROJECT: str = "agent-nexus"

    # ── CORS ────────────────────────────────────────────────────────────
    CORS_ORIGINS: list[str] = ["http://localhost:5173", "http://localhost:3000"]

    @field_validator("DATABASE_URL")
    @classmethod
    def _anchor_sqlite_path(cls, url: str) -> str:
        """Resolve a relative SQLite path against the project root, not the working dir."""
        prefix = "sqlite+aiosqlite:///"
        if url.startswith(prefix):
            path = Path(url[len(prefix):])
            if str(path) != ":memory:" and not path.is_absolute():
                return prefix + (PROJECT_ROOT / path).as_posix()
        return url

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")

    @property
    def embedding_model(self) -> str:
        """The local embedding model in use: the fine-tuned one only when the flag is on."""
        if self.RETRIEVAL_FINETUNED and self.FINETUNED_EMBEDDING_MODEL:
            return self.FINETUNED_EMBEDDING_MODEL
        return self.EMBEDDING_MODEL_NAME

    @property
    def reranker_model(self) -> str:
        """The cross-encoder in use: the fine-tuned one only when the flag is on."""
        if self.RETRIEVAL_FINETUNED and self.FINETUNED_RERANKER_MODEL:
            return self.FINETUNED_RERANKER_MODEL
        return self.RERANKER_MODEL_NAME


@lru_cache
def get_settings() -> Settings:
    """Return the cached application settings singleton."""
    return Settings()
